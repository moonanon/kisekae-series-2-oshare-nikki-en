"""The wardrobe lists in the title screen's demo (it plays when the title is left alone), applied by redraw.apply.

Bank 0x2a draws its own copies of the wardrobe's menus: one tile block (`5f:4cc2`, ids 00-43, the rest blank), the first menu as a
whole map (32 wide) and the next two as pieces 11 cells wide, copied to the left of her picture. The longest name needs one more cell, so
the last piece is copied 12 wide. The wording is that of the real menus.
"""
import narrow

TILES, POOL, BLANK = (0x5f, 0x4cc2), range(0x44), 0xd0
MENU, PARTS, CLOTHES = (0x5f, 0x4f00), (0x5f, 0x4f3c), (0x5f, 0x4f5a)
COL, ROWS = 2, (2, 4, 6, 8)
LISTS = {                                       # map: (width, width in English, labels)
    MENU: (32, 32, ('Change', 'Pick Pattern', 'Save Pattern')),
    PARTS: (11, 11, ('Clothes', 'Shoes', 'Hats')),
    CLOTHES: (11, 12, ('Smock Dress', 'Dress', 'Knee-Length Skirt', 'Preppy Dress')),
}


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    tiles = mods[TILES] = bytearray(uses[TILES][0]['data'])
    tiles[:16 * len(POOL)] = bytes(16 * len(POOL))
    pool = iter(POOL)
    for key, (old, new, labels) in LISTS.items():
        data = uses[key][0]['data']
        rows = [bytearray(data[i:i + old]) + bytes([BLANK] * (new - old)) for i in range(0, len(data), old)]
        for r, text in zip(ROWS, labels):
            n = (narrow.width(text) + 1 + 7) // 8
            limit = min(new, 12) - COL
            if n > limit:
                raise SystemExit(f'demo label {text!r} needs {n} cells, has {limit}')
            ids = [next(pool) for _ in range(n)]
            rows[r][COL:COL + limit] = bytes(ids + [BLANK] * (limit - n))
            raw = narrow.strip(n, [(text, 1)])
            for k, t in enumerate(ids):
                tiles[16 * t:16 * t + 16] = raw[16 * k:16 * k + 16]
        mods[key] = bytearray(b''.join(rows))
        if new != old:                          # `ld hl,9800 / ld de,d000 / ld b,width / ld c,rows` after the unpacking
            at = uses[key][0]['site'] + 3
            if rom[at:at + 8] != bytes([0x21, 0x00, 0x98, 0x11, 0x00, 0xd0, 0x06, old]):
                raise SystemExit('demo: the copy of the clothes list is not what it was')
            rom[at + 7] = new
