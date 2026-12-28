"""English date header: schedule screen, location menu and scene screens (applied by redraw.apply).

Top bar (BG row 1, written by a routine in bank 1 at 0x56e4 from the table at 0x5f15) and bottom bar (window row 1, block
4b:5af5; month and week digits written by the bank 6 routine at 0x6042) were `4月 だい1しゅう (月よう)` with the digits drawn
into single cells. English layout, cells of the 20-cell row ("Apr Week 1 Mon"; the month's tiles are drawn by months.py):

    0 border | 1-2 month | 4-6 "Week" | 7 week digit | 9-10 weekday (top) or 9-13 "Schedule" (bottom)

Every screen that shows the header loads the shared block 4a:7e86 to 0x8d00 (tile ids 0xd0-0xef; five sites). The label tiles go
into that block: ids 0xea-0xee (month digits 10-12 and the parentheses, unused now), and an extension 0xf0-0xfe (0xff is the blank
tile). The "Schedule" label of the bottom bar lives only in the schedule screen's own, longer copy of block 4a:7caf (ids 0xa4+; on
the other screens those ids are the dialogue text buffer). The calendar's weekday letters are single tiles in block 4b:5731.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import narrow  # noqa: E402

SITE = 0x19c2a                      # bank 6: `ld de,7caf / ld c,4a` of the schedule screen's loader (operand offsets)
EXT_BASE = 0xa4                     # first schedule-only tile id (tile 32 of its 4a:7caf copy)
HDR_KEY = (0x4a, 0x7e86)            # shared header block, 32 tiles at 0x8d00 (ids 0xd0-0xef)
HDR_BASE = 0xd0
MONTH = (0xea, 0xeb)                # the month's name, filled in by months.py
WEEK = (0xed, 0xee, 0xf0)           # "Week", 3 tiles
DAYS = 0xf1                         # 7 weekdays x 2 tiles: 0xf1-0xfe
SCHED = 0xa4                        # "Schedule", 5 tiles (schedule screen only)
BAR_MONTH = (0xa9, 0xaa)            # the bottom bar's month, which can be a later one than the top bar's
WEEKDAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
SCHEDULE_TEXT = 'Schedule'
TOP_ROW = bytes([0x8c, *MONTH, 0xd0, *WEEK, *[0xd0] * 12, 0x8c])
WINDOW_ROW = bytes([0xd0, *BAR_MONTH, 0xd0, *WEEK, 0xd0, 0xd0, *range(SCHED, SCHED + 5), *[0xd0] * 6])
TOP_TABLE = 0x5f15
OLD_TOP_ROW = bytes.fromhex('8cd0d0d8d0d0d2d3d0d4d5d6d0d0edd8d7d6ee8c')
WEEKDAY_CODE = 0x3f20               # bank 0, free: writes the two weekday cells at 0x9829 from tile DAYS + 2 * weekday
WEEKDAY_SITE = 0x5749               # bank 1: `ld hl,982f / call 09c1 / ld a,(c578) / add a,d8 / ld (hl),a`
WEEK_SITE = 0x57eb                  # bank 1: `ld hl,9828`, the week digit's cell
OLD_WEEKDAY = bytes.fromhex('212f98cdc109fa78c5c6d877')
CAL_LETTERS = {0x01: 'M', 0x08: 'T', 0x0f: 'W', 0x16: 'T', 0x04: 'F', 0x09: 'S', 0x10: 'S'}   # tiles of block 4b:5731
CAL_FRAMED = (0x04, 0x09, 0x10)      # right page: columns 0-1 are the page edge
CAL_ABOVE = {0x0e: 0, 0x05: 0, 0x15: 2, 0x07: 2, 0x0c: 2}   # tile above a letter: first column of the kanji's top row

CALENDARS = ((0x4b, 0x5731), (0x4b, 0x526a))   # both hold the same calendar in tiles 0x00-0x1b
BUTTON = 0x20                       # tiles 0x20-0x21: けってい over "GO!"
BUTTON_TEXT = ('.##..#..#', '#..#.#.#.', '#..#.##..', '#..#.#.#.', '.##..#..#')


def strip_tiles(text: str, n: int) -> list[bytes]:
    raw = narrow.strip(n, [(text, 1 if 1 + narrow.width(text) <= 8 * n else 0)])
    return [raw[16 * k:16 * k + 16] for k in range(n)]


def header_tiles() -> dict:
    """-> {tile id: 16 bytes} of the shared header block."""
    out = {}
    for i, t in zip(WEEK, strip_tiles('Week', 3)):
        out[i] = t
    for i in MONTH:
        out[i] = bytes(16)
    for d, day in enumerate(WEEKDAYS):
        for k, t in enumerate(strip_tiles(day, 2)):
            out[DAYS + 2 * d + k] = t
    return out


def schedule_tiles() -> bytes:
    return b''.join(strip_tiles(SCHEDULE_TEXT, 5)) + bytes(16 * len(BAR_MONTH))


def draw_letter(data: bytearray, t: int, ch: str) -> None:
    px = [[((data[16 * t + 2 * y] >> (7 - x)) & 1) | (((data[16 * t + 2 * y + 1] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]
    x0 = 2 if t in CAL_FRAMED else 0
    ink = max((px[y][x] for y in range(6) for x in range(x0, 8)), default=3) or 3
    for y in range(7):
        for x in range(x0, 8):
            px[y][x] = 0
    glyph = narrow.rows(ch)
    for y in range(7):
        for x, c in enumerate(glyph[y]):
            if c == '#':
                px[y][x0 + 1 + x] = ink
    for y in range(8):
        lo = sum((px[y][x] & 1) << (7 - x) for x in range(8))
        hi = sum(((px[y][x] >> 1) & 1) << (7 - x) for x in range(8))
        data[16 * t + 2 * y:16 * t + 2 * y + 2] = bytes((lo, hi))


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    # 1. header labels in the shared block (all five screens), "Schedule" in the schedule screen's own copy of 4a:7caf
    hdr = bytearray(uses[HDR_KEY][0]['data'])
    assert len(hdr) == 16 * 32, len(hdr)
    hdr += bytes(16 * (0xff - 0xf0))
    for i, t in header_tiles().items():
        hdr[16 * (i - HDR_BASE):16 * (i - HDR_BASE + 1)] = t
    mods[HDR_KEY] = hdr
    base = uses[(0x4a, 0x7caf)][0]['data']
    site = next(u for u in uses[(0x4a, 0x7caf)] if u['de_at'] == SITE)
    assert len(base) == 16 * (EXT_BASE - 0x84), len(base)
    key = (0x4a, 'schedule')
    data = bytes(base) + schedule_tiles()
    uses[key] = [{'data': data, 'dest': 0x8840, 'de_at': site['de_at'], 'c_at': site['c_at']}]
    mods[key] = bytearray(data)
    # 2. top bar table and the code that writes its digits and weekday
    assert bytes(rom[TOP_TABLE:TOP_TABLE + 20]) == OLD_TOP_ROW, bytes(rom[TOP_TABLE:TOP_TABLE + 20]).hex()
    rom[TOP_TABLE:TOP_TABLE + 20] = TOP_ROW
    assert bytes(rom[WEEK_SITE:WEEK_SITE + 3]) == bytes.fromhex('212898')
    rom[WEEK_SITE + 1] = 0x27
    assert bytes(rom[WEEKDAY_SITE:WEEKDAY_SITE + 12]) == OLD_WEEKDAY, bytes(rom[WEEKDAY_SITE:WEEKDAY_SITE + 12]).hex()
    assert all(b == 0xff for b in rom[WEEKDAY_CODE:WEEKDAY_CODE + 24]), 'weekday code space not free'
    rom[WEEKDAY_SITE:WEEKDAY_SITE + 12] = bytes([0xcd, WEEKDAY_CODE & 0xff, WEEKDAY_CODE >> 8] + [0] * 9)
    rom[WEEKDAY_CODE:WEEKDAY_CODE + 24] = bytes([0x21, 0x29, 0x98, 0xfa, 0x78, 0xc5, 0x87, 0xc6, DAYS, 0x16, 0x02, 0xf5, 0xcd, 0xc1,
                                                 0x09, 0xf1, 0x22, 0x3c, 0x15, 0x20, 0xf6, 0xc9, 0xff, 0xff])
    # 3. window bar: map row 1 (the bank 6 routine writes the week digit into cell 7, where the original had it)
    win = mods.setdefault((0x4b, 0x5af5), bytearray(uses[(0x4b, 0x5af5)][0]['data']))
    win[32:52] = WINDOW_ROW
    # 4. calendar weekday letters, on the first planner and on the one with the button
    for key in CALENDARS:
        calendar(mods.setdefault(key, bytearray(uses[key][0]['data'])))
    button(mods[CALENDARS[1]])


def calendar(cal: bytearray) -> None:
    for t, ch in CAL_LETTERS.items():
        draw_letter(cal, t, ch)
    for t, x0 in CAL_ABOVE.items():       # the kanji began one pixel row up, in the bottom row of the tile above
        for k in (14, 15):
            cal[16 * t + k] &= 0xff ^ (0xff >> x0)


def button(data: bytearray) -> None:
    """けってい on the planner's button becomes OK, in its own colours (2 the face, 3 the letters)."""
    for y in range(2, 8):
        row = BUTTON_TEXT[y - 2] if y < 7 else ''
        for x in range(1, 15):
            if y == 7 and x in (1, 14):
                continue
            ink = 0 <= x - 3 < len(row) and row[x - 3] == '#'
            o, bit = 16 * (BUTTON + x // 8) + 2 * y, 0x80 >> x % 8
            data[o] = data[o] | bit if ink else data[o] & ~bit
            data[o + 1] |= bit
