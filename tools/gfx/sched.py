"""English date header: schedule screen, location menu and scene screens (applied by redraw.apply).

Top bar (BG row 1, written by a routine in bank 1 at 0x56e4 from the table at 0x5f15) and bottom bar (window row 1, block
4b:5af5; month and week digits written by the bank 6 routine at 0x6042) were `4月 だい1しゅう (月よう)` with the digits drawn
into single cells. English layout, cells of the 20-cell row:

    0 border | 1-3 "Month" | 5-6 month digits | 8-10 "Week" | 11 week digit | 13-14 weekday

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
MONTH = (0xea, 0xeb, 0xec)          # "Month", 3 tiles
WEEK = (0xed, 0xee, 0xf0)           # "Week", 3 tiles
DAYS = 0xf1                         # 7 weekdays x 2 tiles: 0xf1-0xfe
SCHED = 0xa4                        # "Schedule", 5 tiles (schedule screen only)
WEEKDAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
SCHEDULE_TEXT = 'Schedule'
TOP_ROW = bytes([0x8c, *MONTH, 0xd0, 0xd0, 0xd0, 0xd0, *WEEK, 0xd0, 0xd0, 0xd0, 0xd0, 0xd0, 0xd0, 0xd0, 0xd0, 0x8c])
WINDOW_ROW = bytes([0xd0, *MONTH, 0xd0, 0xd0, 0xd0, 0xd0, *WEEK, 0xd0, 0xd0, SCHED, SCHED + 1, SCHED + 2, SCHED + 3, SCHED + 4,
                    0xd0, 0xd0])
TOP_TABLE = 0x5f15
OLD_TOP_ROW = bytes.fromhex('8cd0d0d8d0d0d2d3d0d4d5d6d0d0edd8d7d6ee8c')
WEEKDAY_CODE = 0x3f20               # bank 0, free: writes the two weekday cells at 0x982d from tile DAYS + 2 * weekday
WEEKDAY_SITE = 0x5749               # bank 1: `ld hl,982f / call 09c1 / ld a,(c578) / add a,d8 / ld (hl),a`
OLD_WEEKDAY = bytes.fromhex('212f98cdc109fa78c5c6d877')
CAL_LETTERS = {0x01: 'M', 0x08: 'T', 0x0f: 'W', 0x16: 'T', 0x04: 'F', 0x09: 'S', 0x10: 'S'}   # tiles of block 4b:5731
CAL_FRAMED = (0x04, 0x09, 0x10)      # right page: columns 0-1 are the page edge
CAL_ABOVE = {0x0e: 0, 0x05: 0, 0x15: 2, 0x07: 2, 0x0c: 2}   # tile above a letter: first column of the kanji's top row


def strip_tiles(text: str, n: int) -> list[bytes]:
    raw = narrow.strip(n, [(text, 1 if 1 + narrow.width(text) <= 8 * n else 0)])
    return [raw[16 * k:16 * k + 16] for k in range(n)]


def header_tiles() -> dict:
    """-> {tile id: 16 bytes} of the shared header block."""
    out = {}
    for ids, text in ((MONTH, 'Month'), (WEEK, 'Week')):
        for i, t in zip(ids, strip_tiles(text, 3)):
            out[i] = t
    for d, day in enumerate(WEEKDAYS):
        for k, t in enumerate(strip_tiles(day, 2)):
            out[DAYS + 2 * d + k] = t
    return out


def schedule_tiles() -> bytes:
    return b''.join(strip_tiles(SCHEDULE_TEXT, 5))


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
    for lo, hi, old, new in ((0x5740, 0x57f8, 0x21, 0x25), (0x5740, 0x57f8, 0x22, 0x26), (0x5740, 0x57f8, 0x28, 0x2b)):
        pat = bytes((0x21, old, 0x98))
        i, n = lo, 0
        while i < hi:
            if bytes(rom[i:i + 3]) == pat:
                rom[i + 1] = new
                n += 1
                i += 3
            else:
                i += 1
        assert n >= 1, (hex(old), n)
    assert bytes(rom[WEEKDAY_SITE:WEEKDAY_SITE + 12]) == OLD_WEEKDAY, bytes(rom[WEEKDAY_SITE:WEEKDAY_SITE + 12]).hex()
    assert all(b == 0xff for b in rom[WEEKDAY_CODE:WEEKDAY_CODE + 24]), 'weekday code space not free'
    rom[WEEKDAY_SITE:WEEKDAY_SITE + 12] = bytes([0xcd, WEEKDAY_CODE & 0xff, WEEKDAY_CODE >> 8] + [0] * 9)
    rom[WEEKDAY_CODE:WEEKDAY_CODE + 24] = bytes([0x21, 0x2d, 0x98, 0xfa, 0x78, 0xc5, 0x87, 0xc6, DAYS, 0x16, 0x02, 0xf5, 0xcd, 0xc1,
                                                 0x09, 0xf1, 0x22, 0x3c, 0x15, 0x20, 0xf6, 0xc9, 0xff, 0xff])
    # 3. window bar: map row 1 and the bank 6 routine that writes its digits
    win = mods.setdefault((0x4b, 0x5af5), bytearray(uses[(0x4b, 0x5af5)][0]['data']))
    win[32:52] = WINDOW_ROW
    lo, hi = 0x18000 + 0x6042 - 0x4000, 0x18000 + 0x60d8 - 0x4000
    for old, new in ((0x21, 0x25), (0x22, 0x26), (0x27, 0x2b)):
        pat = bytes((0x21, old, 0x9c))
        n = 0
        for i in range(lo, hi):
            if bytes(rom[i:i + 3]) == pat:
                rom[i + 1] = new
                n += 1
        assert n >= 1, (hex(old), n)
    # 4. calendar weekday letters
    cal = mods.setdefault((0x4b, 0x5731), bytearray(uses[(0x4b, 0x5731)][0]['data']))
    for t, ch in CAL_LETTERS.items():
        draw_letter(cal, t, ch)
    for t, x0 in CAL_ABOVE.items():       # the kanji began one pixel row up, in the bottom row of the tile above
        for k in (14, 15):
            cal[16 * t + k] &= 0xff ^ (0xff >> x0)
