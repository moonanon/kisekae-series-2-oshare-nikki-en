"""English title screen (applied by redraw.apply).

The logo is plain BG tiles: ids 00-7f from 5d:42f7 (0x9000) and 80-ff from 5e:72ae (0x8800). Two maps place them: the
logo's intro (map 5e:7aa1, attributes 5e:7b34) and the title screen proper (map 5f:478a, attributes 5e:7cc1, loaded through
bank 0 0x0b7e, which the static scan misses); all are 32 wide at 0x9800 and loaded once, by bank 0x28. Map rows 1-5, columns
0-18 held きせかえシリーズ② and おしゃれ日記 in CGB palettes 4 (white, orange, red-orange, red) and 5 (white, orange, pink,
red); row 0 and column 19 are the pink cloud corner and stay. The English logo is drawn there with Fredoka
(src/font/Fredoka.ttf, OFL) and cut into the tile ids only the old logo used; white cells take each map's own blank cell.

The menu entry はじめから is five 8x16 sprites (tiles 00-09 of block 5e:7f4f at 0x8000, one kana in the top half of each,
OBJ colours 2 = fill, 3 = outline) on a small wave; each gets one hand-drawn English letter of "Start".
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import lz  # noqa: E402
import narrow  # noqa: E402

FONT = ROOT / 'src' / 'font' / 'Fredoka.ttf'
LO, HI, MAP, ATTR, OBJ = (0x5d, 0x42f7), (0x5e, 0x72ae), (0x5e, 0x7aa1), (0x5e, 0x7b34), (0x5e, 0x7f4f)
ROWS, COLS = range(1, 6), range(0, 19)
# the title screen proper: map and attributes (18 rows of 32) loaded by `ld hl,9800 / ld de / ld c / call 0b7e` in bank 0x28
SCREEN = {(0x5f, 0x478a): 0xa0876, (0x5e, 0x7cc1): 0xa0885}     # block -> file offset of the `ld de` operand
SIZE, STRETCH, GAP = 22, 1.15, 5                # logo lettering: Fredoka size, vertical stretch, gap between words
HEART = ['.##.##.', '#######', '#######', '.#####.', '..###..', '...#...']
PALS = {4: ('W', 'O', 'D', 'R'), 5: ('W', 'O', 'P', 'R')}

# "Start": inner strokes (fill), outlined by one pixel of colour 3; one letter per sprite
LETTERS = {
    'S': ['.####', '#....', '.###.', '....#', '....#', '####.'],
    't': ['..#..', '#####', '..#..', '..#..', '..#..', '...##'],
    'a': ['.....', '.###.', '....#', '.####', '#...#', '.####'],
    'r': ['.....', '#.##.', '##..#', '#....', '#....', '#....'],
}


def tile_px(t: bytes) -> list[list[int]]:
    return [[(t[2 * y] >> (7 - x) & 1) | (t[2 * y + 1] >> (7 - x) & 1) << 1 for x in range(8)] for y in range(8)]


def px_tile(p: list[list[int]]) -> bytes:
    out = bytearray()
    for row in p:
        out += bytes((sum((v & 1) << (7 - x) for x, v in enumerate(row)), sum((v >> 1) << (7 - x) for x, v in enumerate(row))))
    return bytes(out)


def mask_text(text: str, size: int, spacing: int = 0, stretch: float = 1.0) -> set:
    """Pixels of `text` in Fredoka Bold, drawn at 4x and scaled down (`stretch` makes it taller); top-left at 0, 0."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(str(FONT), 4 * size)
    f.set_variation_by_name('Bold')
    im = Image.new('L', (int(f.getlength(text)) + 32 + 4 * spacing * len(text), 8 * size), 0)
    d = ImageDraw.Draw(im)
    x = 8
    for ch in text:
        d.text((x, 0), ch, font=f, fill=255)
        x += f.getlength(ch) + 4 * spacing
    im = im.crop(im.getbbox())
    im = im.resize((round(im.width / 4), round(im.height * stretch / 4)), Image.BOX)
    return {(x, y) for y in range(im.height) for x in range(im.width) if im.getpixel((x, y)) >= 128}


def ring(pts: set, r: int = 1) -> set:
    grown = set(pts)
    for _ in range(r):
        grown = {(x + dx, y + dy) for x, y in grown for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    return grown


def size(pts: set) -> tuple[int, int]:
    return max(x for x, _ in pts) + 1, max(y for _, y in pts) + 1


def logo() -> dict:
    """-> {(x, y): colour} for the logo, screen pixels (x 0-151, y 8-47)."""
    img = {}

    def stamp(pts, x0, y0, fill, edge=None, r=1):
        pts = {(x0 + x, y0 + y) for x, y in pts}
        if edge:
            for p in ring(pts, r):
                img[p] = edge
        for p in pts:
            img[p] = fill

    # banner: red lettering on an orange bar, as the original
    sm, x = set(), 0                            # the narrow font, each stroke doubled to the right (bold)
    for ch in 'Kisekae Series 2':
        if ch == ' ':
            x += narrow.SPACE + 1
            continue
        g = narrow.rows(ch)
        sm |= {(x + dx + k, y) for y, row in enumerate(g) for dx, c in enumerate(row) if c == '#' for k in (0, 1)}
        x += len(g[0]) + 2
    w = size(sm)[0]
    for y in (15, 16, 17):
        for x in range(6, 14 + w + (17 - y)):
            img[(x, y)] = 'O'
    stamp(sm, 10, 8, 'R')
    # main title: "Fashion" orange, "Diary" pink, both with a 2 px red outline, capitals standing on one baseline
    fa = mask_text('Fashion', SIZE, 1, STRETCH)
    di = mask_text('Diary', SIZE, 1, STRETCH)
    fw, dw = size(fa)[0], size(di)[0]
    x0 = 2 + (148 - (fw + GAP + dw)) // 2
    dx = x0 + fw + GAP
    cap = size(mask_text('D', SIZE, 1, STRETCH))[1]
    top = 47 - 2 - (size(di)[1] - 1)               # the outline under the descender of y ends on row 47
    stamp(fa, x0, top + cap - size(fa)[1], 'O', 'R', 2)
    # the dot of "Diary"'s i becomes a heart: the i's dot is the top run of rows in its columns
    iw = size(mask_text('Di', SIZE, 1, STRETCH))[0]
    col = [p for p in di if size(mask_text('D', SIZE, 1, STRETCH))[0] < p[0] < iw]
    rows_ = sorted({y for _, y in col})
    dot_rows = [y for i, y in enumerate(rows_) if y == i]
    dot = {p for p in col if p[1] in dot_rows}
    di -= dot
    stamp(di, dx, top, 'P', 'R', 2)
    if dot:
        cx = (min(x for x, _ in dot) + max(x for x, _ in dot)) // 2
        cy = (min(y for _, y in dot) + max(y for _, y in dot)) // 2
        heart = {(x, y) for y, row in enumerate(HEART) for x, c in enumerate(row) if c == '#'}
        stamp(heart, dx + cx - 3, top + cy - 3, 'O', 'R')
    return img


def cut(tiles: dict, maps: list, img: dict) -> None:
    """Turn rows 1-5, columns 0-18 of `img` into tiles and write them into every (map, attributes) pair. White cells take each
    map's own blank cell (the one at row 1, column 10). Only tile ids that no map uses outside the region are reused."""
    region = {(r, c) for r in ROWS for c in COLS}
    inside = {m[32 * r + c] for m, _ in maps for r, c in region}
    outside = {m[32 * r + c] for m, _ in maps for r in range(18) for c in range(20) if (r, c) not in region}
    pool = sorted(inside - outside)
    blanks = [(m[32 + 10], a[32 + 10]) for m, a in maps]
    made = {}
    for r in ROWS:
        for c in COLS:
            cell = [[img.get((8 * c + x, 8 * r + y), 'W') for x in range(8)] for y in range(8)]
            colours = {v for row in cell for v in row}
            if colours == {'W'}:
                for (m, a), (bt, ba) in zip(maps, blanks):
                    m[32 * r + c], a[32 * r + c] = bt, ba
                continue
            pal = 4 if 'D' in colours else 5
            assert colours <= set(PALS[pal]), f'title cell {r},{c} mixes {colours}'
            t = px_tile([[PALS[pal].index(v) for v in row] for row in cell])
            if t not in made:
                assert pool, 'title logo needs more tiles than the old logo had'
                made[t] = pool.pop(0)
                tiles[made[t]] = t
            for m, a in maps:
                m[32 * r + c], a[32 * r + c] = made[t], pal
    for code in pool:
        tiles[code] = bytes(16)


def sprites(data: bytearray) -> None:
    for i, ch in enumerate('Start'):
        g = LETTERS[ch]
        pts = {(x + 1, y + 1) for y, row in enumerate(g) for x, c in enumerate(row) if c == '#'}
        px = [[0] * 8 for _ in range(16)]
        for x, y in ring(pts):
            if 0 <= x < 8 and 0 <= y < 8:
                px[y][x] = 3
        for x, y in pts:
            px[y][x] = 2
        t = 2 * i
        data[16 * t:16 * t + 32] = px_tile(px[:8]) + px_tile(px[8:])


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    for key in (LO, HI, MAP, ATTR, OBJ):
        assert len(uses[key]) == 1, key
    lo = mods.setdefault(LO, bytearray(uses[LO][0]['data']))
    hi = mods.setdefault(HI, bytearray(uses[HI][0]['data']))
    maps = [(mods.setdefault(MAP, bytearray(uses[MAP][0]['data'])), mods.setdefault(ATTR, bytearray(uses[ATTR][0]['data'])))]
    for (bank, src), de_at in SCREEN.items():
        assert bytes(rom[de_at:de_at + 3]) == bytes((src & 0xff, src >> 8, 0x0e)) and rom[de_at + 3] == bank
        data = lz.decompress(bytes(rom), bank * 0x4000 + src - 0x4000)[0]
        uses[(bank, src)] = [{'data': data, 'dest': 0x9800, 'de_at': de_at, 'c_at': de_at + 3}]
        mods.setdefault((bank, src), bytearray(data))
    maps.append(tuple(mods[k] for k in SCREEN))
    tiles = {i: bytes((lo if i < 0x80 else hi)[16 * (i & 0x7f):16 * (i & 0x7f) + 16]) for i in range(256)}
    cut(tiles, maps, logo())
    for i, t in tiles.items():
        buf = lo if i < 0x80 else hi
        buf[16 * (i & 0x7f):16 * (i & 0x7f) + 16] = t
    sprites(mods.setdefault(OBJ, bytearray(uses[OBJ][0]['data'])))
