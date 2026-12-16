"""English name entry (bank 0x28 code + bank 0x5b graphics), applied by redraw.apply.

The screen is a 10 x 6 grid of single-tile cells. A press of A reads a character code from the table at 0x464d (16 bytes
a row: 10 cells then padding; page 2 follows page 1 after 6 rows) and stores it in the name buffer `c56e`; the code is a
glyph code of the dialogue/menu font, so Latin codes (english.ENGLISH) print as letters everywhere the name is shown.
Select swaps the page by decompressing a 64-tile block to 0x9000 (5b:7b66 = page 1, 5b:7898 = page 2); the first screen
comes from 5b:735e, which also holds the banner (tiles 0x60-0x7f). The prompt row is in 5b:6f49 (tiles 0xa4-0xac) and the
tilemap 5b:7eb0. Cell (r, c) of the grid is tile CELL_TILE[r][c]; the last cell is the ED button (code f2).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import lz  # noqa: E402
import narrow  # noqa: E402
import english  # noqa: E402
import font  # noqa: E402

CODE_TABLE = 0xa0000 + 0x464d - 0x4000       # bank 0x28: 12 rows of 16 bytes
MENU_FONT = 0xa0000 + 0x4e0c - 0x4000        # bank 0x28: copy of the dialogue font, 16 bytes a glyph, the name slots read it
# Default name, as in the Japanese (るり). The original sets two characters in three places; each is replaced by four.
DEFAULT_NAME = 'Ruri'
BANK = 0xa0000 - 0x4000                      # file offset = BANK + cpu address, bank 0x28
PUT, NEWNAME = 0x7f00, 0x7f10                # free tail of bank 0x28, after nameslots' routine
SLOT_TILES = (0x40, 0x41, 0x42, 0x43)        # the name slots as drawn on the first screen
# 64-tile page blocks loaded by `ld de,nnnn / ld c,5b / call 0b7e`: operand offsets of the de and c immediates
PAGE_SITES = {0x7b66: (0xa0000 + 0x4165 - 0x4000, 0xa0000 + 0x4168 - 0x4000),
              0x7898: (0xa0000 + 0x4172 - 0x4000, 0xa0000 + 0x4175 - 0x4000)}
ED = 0xf2
CELL_TILE = [[0x00, 0x01, 0x02, 0x03, 0x04, 0x1e, 0x1f, 0x20, 0x21, 0x22],
             [0x05, 0x06, 0x07, 0x08, 0x09, 0x26, 0x27, 0x28, 0x29, 0x2a],
             [0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x23, 0x24, 0x25, 0x2b, 0x36],
             [0x0f, 0x10, 0x11, 0x12, 0x13, 0x2d, 0x37, 0x38, 0x39, 0x3a],
             [0x14, 0x15, 0x16, 0x17, 0x18, 0x3b, 0x2e, 0x2f, 0x30, 0x31],
             [0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x32, 0x33, 0x34, 0x35, 0x3c]]
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
LOWER = UPPER.lower()
DIGITS = '0123456789'
MARKS = "'-.,!?&:/♥+"
PAGES = [UPPER + "'-.," + DIGITS + "!?&:/♥+",      # page 1
         LOWER + "'-.," + DIGITS + "!?&:/♥+"]        # page 2 (the original's katakana page)
# the map: the prompt row 15 reads "Name? [typed name] Miyashita" (the family name is fixed; western order)
PROMPT = {'tiles': (0x24, 0x25, 0x26, 0x27), 'text': 'Name?', 'family': (0x28, 0x29, 0x2a, 0x2b, 0x2c), 'family_text': 'Miyashita'}
ROW15 = [0xaf, 0xd0, 0xa4, 0xa5, 0xa6, 0xa7, 0xd0, 0x40, 0x41, 0x42, 0x43, 0x44, 0xd0, 0xa8, 0xa9, 0xaa, 0xab, 0xac, 0xd0, 0xaf]
BANNER = 'Enter a Name'
HINT, HINT_TILES = 'SELECT: A/a', tuple(range(0x45, 0x4d))
BANNER_TILES = ([0x62 + k for k in range(14)], [0x72 + k for k in range(14)])


def page_codes(page: int) -> list[int]:
    chars = PAGES[page]
    codes = [english.ENGLISH[c] for c in chars]
    codes += [0x00] * (59 - len(codes))     # blank cells type a space
    return codes + [ED]


def centred_rows(ch: str) -> list[int]:
    """Eight row bytes of a glyph centred in an 8 px cell."""
    left, adv = font.metrics(ch)
    w = adv - 1
    shift = (8 - w) // 2
    return [((r << left) & 0xff) >> shift for r in font.rows(ch)]


def left_tile_bytes(ch: str) -> bytes:
    """A glyph at the left edge of its tile (the typed name is laid out by tools/gfx/nameslots.py)."""
    left, _ = font.metrics(ch)
    return b''.join(bytes((((r << left) & 0xff),) * 2) for r in font.rows(ch))


def tile_bytes(ch: str) -> bytes:
    if ch == ' ':
        return bytes(16)
    return b''.join(bytes((r, r)) for r in centred_rows(ch))


def draw_grid(data: bytearray, page: int) -> None:
    codes = page_codes(page)
    for r in range(6):
        for c in range(10):
            code = codes[r * 10 + c]
            if code == ED:
                continue
            ch = next(k for k, v in english.ENGLISH.items() if v == code)
            t = CELL_TILE[r][c]
            data[16 * t:16 * t + 16] = tile_bytes(ch)


def pixels(data: bytes, t: int) -> list[list[int]]:
    return [[((data[16 * t + 2 * y] >> (7 - x)) & 1) | (((data[16 * t + 2 * y + 1] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]


def put(data: bytearray, t: int, px: list[list[int]]) -> None:
    for y in range(8):
        lo = sum((px[y][x] & 1) << (7 - x) for x in range(8))
        hi = sum(((px[y][x] >> 1) & 1) << (7 - x) for x in range(8))
        data[16 * t + 2 * y:16 * t + 2 * y + 2] = bytes((lo, hi))


def draw_banner(data: bytearray) -> None:
    """Remove the kanji (colour 3) from the plate and draw the English text in the free band (rows 4-11 of 16)."""
    w = 8 * len(BANNER_TILES[0])
    canvas = [[0] * w for _ in range(16)]
    for half, ids in enumerate(BANNER_TILES):
        for k, t in enumerate(ids):
            p = pixels(data, t)
            for y in range(8):
                for x in range(8):
                    canvas[8 * half + y][8 * k + x] = 0 if p[y][x] == 3 else p[y][x]
    text = [[0] * w for _ in range(8)]
    x0 = (w - narrow.width(BANNER)) // 2
    narrow.draw(text, BANNER, x0)
    for y in range(8):
        for x in range(w):
            if text[y][x]:
                canvas[4 + y][x] = 3
    for half, ids in enumerate(BANNER_TILES):
        for k, t in enumerate(ids):
            put(data, t, [[canvas[8 * half + y][8 * k + x] for x in range(8)] for y in range(8)])


def patch_default_name(rom: bytearray) -> None:
    codes = [english.ENGLISH[c] for c in DEFAULT_NAME]
    call = lambda to: bytes((0xcd, to & 0xff, to >> 8))
    draw = lambda code, to: bytes((0x3e, code)) + call(to)

    def put(cpu, code, size=None, old=b''):
        at, size = BANK + cpu, size or len(code)
        assert bytes(rom[at:at + len(old)]) == old, hex(cpu)
        rom[at:at + size] = code + bytes(size - len(code))     # rest is NOPs

    assert all(b == 0xff for b in rom[BANK + PUT:BANK + NEWNAME + 32]), 'default name space not free'
    # PUT: ld (d1bf),a; call 42f4 (draw into slot d1bc); ld hl,d1bc; inc (hl); ld a,(hl)
    put(PUT, bytes.fromhex('eabfd1 cdf442 21bcd1 34 7e c9'.replace(' ', '')))
    # NEWNAME: the buffer of a new game
    put(NEWNAME, bytes.fromhex('216ec5') + b''.join(bytes((0x3e, c, 0x22)) for c in codes) + bytes.fromhex('36ffc9'))
    put(0x49ff, call(NEWNAME), 15, bytes((0x3e, 0x4d, 0xea, 0x6e, 0xc5)))
    # the empty name given by ED, up to the terminator code at 41f8
    put(0x41da, b''.join(draw(c, PUT) for c in codes), 0x41f8 - 0x41da, bytes((0x3e, 0x4d, 0xea, 0xbf, 0xd1)))
    # the first screen: four letters, then the cursor blank in slot 4
    blank = bytes((0x3e, 0xef, 0xea, 0xbf, 0xd1)) + call(0x42f4)
    put(0x40a3, b''.join(draw(c, PUT) for c in codes) + blank, 0x40ef - 0x40a3, bytes((0x3e, 0x4d, 0xea, 0xbf, 0xd1)))


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    # menu font copy: English glyphs at their codes, left-aligned (nameslots.py places them by advance width)
    for ch, code in english.ENGLISH.items():
        rom[MENU_FONT + 16 * code:MENU_FONT + 16 * code + 16] = left_tile_bytes(ch) if ch != ' ' else bytes(16)
    # code table: both pages
    for page in range(2):
        codes = page_codes(page)
        for r in range(6):
            at = CODE_TABLE + 16 * (6 * page + r)
            rom[at:at + 10] = bytes(codes[10 * r:10 * r + 10])
    patch_default_name(rom)
    # tiles: the first screen, the two page blocks, the prompt row; map row 15
    first = mods.setdefault((0x5b, 0x735e), bytearray(uses[(0x5b, 0x735e)][0]['data']))
    draw_grid(first, 0)
    draw_banner(first)
    for t, ch in zip(SLOT_TILES, DEFAULT_NAME):
        first[16 * t:16 * t + 16] = tile_bytes(ch)
    for src, (de_at, c_at) in PAGE_SITES.items():
        key = (0x5b, src)
        data = lz.decompress(bytes(rom), 0x5b * 0x4000 + src - 0x4000)[0]
        uses[key] = [{'data': data, 'dest': 0x9000, 'de_at': de_at, 'c_at': c_at}]
        mods[key] = bytearray(data)
        draw_grid(mods[key], 0 if src == 0x7b66 else 1)
    prompt = mods.setdefault((0x5b, 0x6f49), bytearray(uses[(0x5b, 0x6f49)][0]['data']))
    for ids, text in ((PROMPT['tiles'], PROMPT['text']), (PROMPT['family'], PROMPT['family_text'])):
        raw = narrow.strip(len(ids), [(text, 1)])
        for k, t in enumerate(ids):
            prompt[16 * t:16 * t + 16] = raw[16 * k:16 * k + 16]
    tmap = mods.setdefault((0x5b, 0x7eb0), bytearray(uses[(0x5b, 0x7eb0)][0]['data']))
    tmap[15 * 32:15 * 32 + 20] = bytes(ROW15)
    # the Japanese never says that Select swaps the pages; a hint under the grid does
    raw = narrow.strip(len(HINT_TILES), [(HINT, 1)])
    for k, t in enumerate(HINT_TILES):
        assert not any(first[16 * t:16 * t + 16]), f'hint tile {t:#x} is in use'
        first[16 * t:16 * t + 16] = raw[16 * k:16 * k + 16]
    tmap[13 * 32 + 1:13 * 32 + 1 + len(HINT_TILES)] = bytes(HINT_TILES)
