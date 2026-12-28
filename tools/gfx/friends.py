"""English Friends list screen (`おともだち`), applied by redraw.apply.

The screen's loader (bank 6 0x60e0) loads block 4b:449f to 0x9000: 56 kana tiles (ids 0x00-0x33) plus the arrows (0x38 ▼, 0x39 ▲).
Names and the two hint lines are tile-id strings in bank 6, drawn by code: 11 records of 14 cells ending in 0xff from 0x653f (ten
friends, one empty), then the hints `▼つぎのリスト` and `▲まえのリスト` (7 cells each). The English text is drawn into fresh tiles
(ids 0x05-0x37, then 0x3a-0x7f) and the records and hints point at them. The title `おともだち` is tiles 0x00-0x04.

A friend's profile (window 0x1f) draws its text into tiles 0x30-0x7f. The original only wipes the two arrows there, because the rest
was blank; the English names use those tiles, so all of them are wiped. Going back to the list loads the block again.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import narrow  # noqa: E402

KEY = (0x4b, 0x449f)
RECORDS = 0x1a53f                    # bank 6 0x653f, 11 records x 15 bytes (14 cells + 0xff)
HINTS = 0x1a6f5                      # bank 6 0x66f5: 7 cells ▼..., ff, 7 cells ▲..., ff
ARROW_DOWN, ARROW_UP, BLANK = 0x38, 0x39, 0xd0
PROFILE_WIPE = 0x1a30d               # bank 6 0x630d: `ld de,9380 / ld bc,0020`, before a profile's text
NAMES = ('Yuta Akashi', 'Ken Aoyagi', 'Shunsuke Midorikawa', 'Mitsuhiko Kanazawa', 'Ginji Hoshioka', 'Takashi Nishikiori',
         'Kaoru Minase', 'Miyuki Shiraishi', 'Shuri Hanamura', 'Reika Kisaragi')
NEXT, PREV = 'Next list', 'Prev list'
OLD_FIRST = bytes.fromhex('0506 07d0 0809 0ad0 d0d0 d0d0 d0d0 ff'.replace(' ', ''))
OLD_HINTS = bytes.fromhex('38313233 2e2f30 ff 392c2d33 2e2f30'.replace(' ', ''))


def free_ids():
    yield from range(0x05, 0x38)
    yield from range(0x3a, 0x80)


def cells_for(text: str) -> int:
    n = 1
    while narrow.width(text) + 1 > 8 * n:
        n += 1
    return n


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    data = mods.setdefault(KEY, bytearray(uses[KEY][0]['data']))
    ids = free_ids()

    def draw(text: str) -> list[int]:
        n = cells_for(text)
        raw = narrow.strip(n, [(text, 1)])
        out = []
        for k in range(n):
            t = next(ids)
            data[16 * t:16 * t + 16] = raw[16 * k:16 * k + 16]
            out.append(t)
        return out

    data[0:80] = narrow.strip(5, [('Friends', 5)])          # title, tiles 0-4
    assert bytes(rom[RECORDS:RECORDS + 15]) == OLD_FIRST, bytes(rom[RECORDS:RECORDS + 15]).hex()
    for i, name in enumerate(NAMES):
        cells = draw(name)
        assert len(cells) <= 14, name
        rom[RECORDS + 15 * i:RECORDS + 15 * i + 15] = bytes(cells + [BLANK] * (14 - len(cells)) + [0xff])
    assert bytes(rom[HINTS:HINTS + 15]) == OLD_HINTS, bytes(rom[HINTS:HINTS + 15]).hex()
    for first, arrow, text in ((HINTS, ARROW_DOWN, NEXT), (HINTS + 8, ARROW_UP, PREV)):
        cells = draw(text)
        assert len(cells) <= 6, text
        rom[first:first + 7] = bytes([arrow] + cells + [BLANK] * (6 - len(cells)))
    assert bytes(rom[PROFILE_WIPE:PROFILE_WIPE + 6]) == bytes.fromhex('118093012000')
    rom[PROFILE_WIPE:PROFILE_WIPE + 6] = bytes.fromhex('110093010005')      # 9300, 0x500 bytes
