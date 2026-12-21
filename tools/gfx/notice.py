"""The notice an old (not Color) Game Boy shows: the logo and "This cartridge is for Game Boy Color only." in four greys.

Tiles 5f:503c (to 0x8800, ids 80-ff) and map 5f:55aa (32 wide), loaded by bank 0x2a 0x4b36. Id 7f is the blank cell.
"""
import narrow
import title

TILES, MAP = (0x5f, 0x503c), (0x5f, 0x55aa)
GREY = {'W': 0, 'O': 1, 'P': 2, 'D': 2, 'R': 3}
LOGO_DOWN = 8                                  # rows below its place on the title screen
LINES = ((80, 'This cartridge is for'), (96, 'Game Boy Color only.'), (112, 'Please use it in a Game Boy Color.'))


def apply(mods: dict, uses: dict) -> None:
    px = [[0] * 160 for _ in range(144)]
    for (x, y), c in title.logo().items():
        if 0 <= x < 160:
            px[y + LOGO_DOWN][x] = GREY[c]
    for y, text in LINES:
        row = [[0] * 160 for _ in range(8)]
        narrow.draw(row, text, (160 - narrow.width(text)) // 2)
        for i in range(8):
            px[y + i] = [3 if v else 0 for v in row[i]]
    tiles, cells, ids = bytearray(), bytearray(uses[MAP][0]['data']), {bytes(16): 0x7f}
    for r in range(18):
        for c in range(20):
            t = title.px_tile([px[8 * r + y][8 * c:8 * c + 8] for y in range(8)])
            if t not in ids:
                ids[t] = 0x80 + len(tiles) // 16
                tiles += t
            cells[32 * r + c] = ids[t]
    size = len(uses[TILES][0]['data'])
    if len(tiles) > size:
        raise SystemExit('notice: too many tiles')
    mods[TILES], mods[MAP] = tiles + bytes(size - len(tiles)), cells
