"""Redraw the Japanese lettering that is pixel tiles (not text) as English: decode the game's LZ blocks, draw narrow-font
strips over the label tiles, recompress, put the new stream in a free bank and repoint every call that loads the block.

    from redraw import apply; apply(rom_bytearray)           # used by tools/build.py

SPEC: (bank, address of the original stream) -> [(first tile, cells, English), ...]. A strip is `cells` consecutive 8x8 tiles
(from the screens' tilemaps), cleared and redrawn left-aligned at pixel 1.
SCREENS: a tile block + the tilemap block that places its strips. Each strip names its map cell (row, col), the old cells to
clear, the tile ids to draw into (`tiles`, or `alloc`: take that many blank tiles from the block) and the English; the map
is rewritten to point at them. `free` lists the tiles an allocation may use: tiles the engine draws text into at run
time (season, time of day, numbers) look blank in the block, so only ranges checked on screen go here. Map codes are signed tile numbers: block tile i at 0x9000 is code i, at 0x8800 code 0x80 + i.
Streams go to banks GFX_BANKS at 0x4001 (byte 0x4000 of a bank is its own number).
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import lz  # noqa: E402
import narrow  # noqa: E402
import static_scan  # noqa: E402

GFX_BANKS = range(120, 128)   # byte 0x4000 of a bank holds its own number: streams start at 0x4001

SPEC = {
    # command menu and status screen labels (tiles to 0x9000)
    (0x56, 0x76d7): [(0x0b, 4, 'Phone'), (0x0f, 5, 'Compact'), (0x14, 5, 'Outfits'), (0x1b, 4, 'Items'), (0x1f, 3, 'Save'),
                     (0x22, 8, 'B: Back'), (0x2a, 5, 'Status'), (0x2f, 6, 'Schedule')],
    # the title "コマンド" (tiles to 0x8800; map code f3-f6 = tile 0x73 here)
    (0x56, 0x72fb): [(0x73, 4, 'Menu')],
    # Items screen title
    (0x4c, 0x72b7): [(0x18, 4, 'Items')],
    # Save screen: slot title ("File" + digit), empty-slot text (map cells 0-3 and 0c, 0d-11 of this block)
    (0x59, 0x4f3c): [(0x30, 4, 'File'), (0x3c, 1, ' '), (0x3d, 5, 'Empty')],
    # Melody screen: "メロディ" (tiles 0x79-0x7c to 0x9000; the digit tiles stay)
    (0x5c, 0x73f3): [(0x79, 4, 'Melody')],
    # Outfits list hint: "ページきりかえ／" and "セレクトボタン"
    **{key: [(0x70, 8, 'Change page:'), (0x78, 7, 'SELECT')] for key in ((0x53, 0x688d), (0x5b, 0x66ba))},
    # shop lists: "しょじきん" (the "▲まえ ▼つぎのリスト" line is in lists.py)
    **{(0x53, at): [(0x6e, 5, 'Money')] for at in (0x6306, 0x4d6c, 0x54b3, 0x4610, 0x5b9d)},
    # mail address list: "メール アドレス"
    (0x5c, 0x4d69): [(0x6d, 3, '  Mail'), (0x70, 4, 'list')],
    (0x5c, 0x53ed): [(0x7d, 3, 'Mail')],
    # sending and receiving: "そうしん" and "じゅしん" share tiles, so only "Mail" is kept; "送信中"
    (0x5d, 0x4001): [(0x00, 3, 'Mail'), (0x03, 6, ''), (0x20, 3, 'Wait...')],
    (0x5d, 0x59b9): [(0x20, 3, 'Wait...')],
}

# "受信中" is its own first tile followed by the last two of "送信中": (block, from tile, to tile).
COPIES = [((0x5d, 0x4001), 0x20, 0x32), ((0x5d, 0x59b9), 0x20, 0x32)]



SCREENS = [
    # title こうえん: its last two letters were shared with しょじきん and まえのリスト
    {'name': 'park menu', 'tiles': (0x53, 0x4d6c), 'map': (0x53, 0x5064), 'blank': 0xd0, 'free': range(0x60, 0x6c), 'strips': [
        {'text': 'Park', 'alloc': True, 'at': (1, 4), 'old': 4}]},
    {'name': 'shop menu', 'tiles': (0x5b, 0x6af4), 'map': (0x5c, 0x7749), 'blank': 0xd0, 'free': range(0x13, 0x60), 'strips': [
        {'at': (2, 2), 'old': 5, 'alloc': True, 'text': 'Boutique'},
        {'at': (4, 2), 'old': 2, 'alloc': True, 'text': 'Shoes'},
        {'at': (6, 2), 'old': 3, 'alloc': True, 'text': 'Makeup'},
        {'at': (8, 2), 'old': 9, 'alloc': True, 'text': 'Jobs & more'}]},
    {'name': 'status', 'tiles': (0x56, 0x76d7), 'map': (0x56, 0x7a8e), 'blank': 0xd0, 'free': range(0x35, 0x4d), 'strips': [
        {'at': (8, 1), 'old': 3, 'alloc': True, 'text': 'Money'},
        {'at': (10, 1), 'old': 5, 'alloc': True, 'text': 'Clothes'},
        {'at': (12, 1), 'old': 5, 'alloc': True, 'text': 'Patterns'},
        {'at': (14, 3), 'old': 5, 'alloc': True, 'text': 'Current'},
        {'at': (15, 2), 'old': 8, 'alloc': True, 'text': 'Style Points'}]},
    {'name': 'phone menu', 'tiles': (0x5d, 0x59b9), 'map': (0x5c, 0x74a6), 'blank': 0xd0, 'free': range(0x58, 0x80), 'strips': [
        {'tiles': [0, 1, 2], 'text': 'Mail'},
        {'tiles': [3, 4, 5], 'text': 'Net'},
        {'at': (7, 2), 'old': 4, 'alloc': True, 'text': 'Melody'}]},
    {'name': 'news title', 'tiles': (0x5b, 0x46bf), 'map': None, 'strips': [
        {'tiles': [0x79, 0x7a, 0x7b, 0x7c, 0x7d, 0x7e, 0x7f, 0x77], 'text': 'Fashion News', 'center': True}]},
    {'name': 'closet title', 'tiles': (0x5c, 0x59a1), 'map': None, 'strips': [
        {'tiles': [0x6e, 0x6f, 0x70, 0x71, 0x72], 'text': 'Outfits', 'center': True}]},
]

# Compact and dresser makeup screens. Every label comes from one block of kana tiles that the labels share, so English
# cannot go over the kana in place: all the labels are drawn again into the kana and blank tiles (digits 3a-3d, the frame
# 4b-4d and the arrows 34-37 and the border 59-5f stay).
MAKEUP_TILES = (0x4d, 0x71a1)
MAKEUP_POOL = [*range(0x10, 0x34), 0x38, 0x39, *range(0x3e, 0x4b), *range(0x4e, 0x59), *range(0x60, 0x80)]
# Rows of tile numbers kept as plain bytes, ff-terminated and drawn by code (banks 7 and 8): (old row, English).
# "Pattern 1" to "Pattern 4" share the word's four tiles; the number has a tile of its own, a space away from the word.
MAKEUP_ROWS = [
    ('10111213d0d0d0', 'Lips'), ('141516171819d0', 'Eyeshadow'), ('1a1b151c1d1e1f', 'Face color'),
    ('25141d1e1fd0d0', 'Hair color'), ('2627282914d0d0', 'Nail polish'), ('2a152b141f2cd0', 'Nail art'),
    ('2d2e2f2cd0d0d0', 'Reset'), ('4748494ad0d0d0', 'Save'), ('201521d0d0', 'Makeup'), ('20152122231f24', 'Patterns'),
    ('22231f244748494a', 'Save pattern'), ('3e1f3f4041424344', 'Change page:'), ('2e45212c462324d0', 'SELECT'),
] + [(f'22231f24{0x3a + i:02x}', f'Pattern {i + 1}') for i in range(4)]
# Pattern list and pattern saving screens: (map block, row, col, old cells, English)
MAKEUP_MAPS = [((0x4d, at), row, 2, 5, f'Pattern {i + 1}') for at in (0x7550, 0x75ea) for i, row in enumerate((2, 4, 6, 8))]
MAKEUP_MAPS += [((0x4d, at), row, col, n, text) for at in (0x7550, 0x75ea) for row, col, n, text in
                ((4, 11, 7, 'Nothing'), (6, 12, 5, 'saved.'))]
MAKEUP_MAPS += [((0x4d, 0x7550), 14, 2, 13, 'Save pattern'),
                ((0x4d, 0x75ea), 14, 2, 9, 'Pick a makeup'), ((0x4d, 0x75ea), 16, 2, 5, 'pattern!')]


def apply_makeup(rom: bytearray, mods: dict, uses: dict) -> None:
    tiles = mods.setdefault(MAKEUP_TILES, bytearray(uses[MAKEUP_TILES][0]['data']))
    pool, drawn = list(MAKEUP_POOL), {}

    def draw(text: str) -> list[int]:
        if text.startswith('Pattern '):
            word, number = draw('Pattern'), 'number ' + text[-1]
            if number not in drawn:
                x = 1 + narrow.width('Pattern ') - 8 * len(word)
                drawn[number] = [pool.pop(0)]
                tiles[16 * drawn[number][0]:16 * drawn[number][0] + 16] = narrow.strip(1, [(text[-1], x)])
            return word + drawn[number]
        if text not in drawn:
            n = cells_for(text)
            if len(pool) < n:
                raise SystemExit(f'makeup labels: no tiles left for {text!r}')
            drawn[text] = [pool.pop(0) for _ in range(n)]
            draw_strip(tiles, drawn[text], text)
        return drawn[text]

    for old, text in MAKEUP_ROWS:
        row = bytes.fromhex(old)
        new = draw(text)
        if len(new) > len(row):
            raise SystemExit(f'makeup row: {text!r} needs {len(new)} cells, has {len(row)}')
        new = bytes(new) + bytes([0xd0]) * (len(row) - len(new))
        found = 0
        for bank in (7, 8):
            lo, hi = bank * 0x4000, (bank + 1) * 0x4000
            i = rom.find(row + b'\xff', lo, hi)
            while i != -1:
                rom[i:i + len(row)] = new
                found += 1
                i = rom.find(row + b'\xff', i + 1, hi)
        if not found:
            raise SystemExit(f'makeup row {old} not found')
    for key, row, col, old, text in MAKEUP_MAPS:
        tmap = mods.setdefault(key, bytearray(uses[key][0]['data']))
        new = draw(text)
        for k in range(max(old, len(new))):
            tmap[row * 32 + col + k] = new[k] if k < len(new) else 0xd0


# Status screen date header. The engine draws the season and the time of day into small tile windows (a record in bank 1:
# map address, VRAM address, size) and writes the weekday cell and month digits from code in bank 0x25. English needs wider
# windows, so the records point at free tiles, months.py replaces the month digits and the weekday code writes three cells: "Mon" = 3 tiles at WEEKDAY.
WEEKDAY = 0x4d                  # 7 weekdays x 3 tiles: 0x4d-0x61
SEASON, TIME = 0x6b, 0x71       # dynamic windows: 6 and 8 tiles
STATUS_MONTH = 0x62             # the month's name, two tiles filled in by months.py
HEADER_CELLS = [(1, c, SEASON + c - 2) for c in range(2, 8)] + [(5, c, TIME + c - 2) for c in range(2, 10)] + \
    [(2, 2, STATUS_MONTH), (2, 3, STATUS_MONTH + 1), (3, 2, 0x7c), (3, 3, 0x7d), (3, 4, 0x7e)]
HEADER_CLEAR = [(2, 4), (2, 5), (2, 6), (2, 7), (1, 8), (1, 9), (1, 10), (3, 6), (3, 7), (3, 8), (4, 5), (4, 6), (4, 7), (4, 8), (4, 9), (4, 10), (5, 10)]
STATUS_HEADER = {'name': 'status header', 'tiles': (0x56, 0x76d7), 'map': (0x56, 0x7a8e), 'blank': 0xd0, 'free': range(0), 'strips': (
    [{'tiles': [WEEKDAY + 3 * i + k for k in range(3)], 'text': d} for i, d in enumerate(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'))] +
    [{'tiles': list(range(SEASON, SEASON + 14)), 'text': ''},
     {'tiles': [STATUS_MONTH, STATUS_MONTH + 1], 'text': ''}, {'tiles': [0x7c, 0x7d, 0x7e], 'text': 'Week'}]),
    'cells': HEADER_CELLS, 'clear': HEADER_CLEAR}
SCREENS.append(STATUS_HEADER)

# Code and data patched in place: (ROM file offset, old bytes, new bytes).
WEEKDAY_CODE = 0x3f00           # bank 0, free: writes the three weekday cells at 0x9882 (row 4)
CODE = [
    # bank 0 routine: three consecutive tiles starting at WEEKDAY + 3 * weekday
    (WEEKDAY_CODE, bytes([0xff] * 24), bytes([0x21, 0x82, 0x98, 0xfa, 0x78, 0xc5, 0x5f, 0x87, 0x83, 0xc6, WEEKDAY, 0x16, 0x03,
                                              0xf5, 0xcd, 0xc1, 0x09, 0xf1, 0x22, 0x3c, 0x15, 0x20, 0xf6, 0xc9])),
    # bank 0x25 header routine: replace "ld hl,98a2 / ld a,(c578) / add a,d8 / push af / call 09c1 / pop af / ld (hl),a"
    (0x25 * 0x4000 + 0x46d9 - 0x4000, bytes.fromhex('21a298fa78c5c6d8f5cdc109f177'), bytes([0xcd, WEEKDAY_CODE & 0xff, WEEKDAY_CODE >> 8] + [0] * 11)),
    # season window: 6 tiles at SEASON; time-of-day window: 8 tiles at TIME (bank 1, records at 5e4d and 5e56)
    (0x5e4d, bytes.fromhex('429800900120000200'), bytes([0x42, 0x98]) + (0x9000 + 16 * SEASON).to_bytes(2, 'little') + bytes([0x01]) + (6 * 16).to_bytes(2, 'little') + bytes([0x02, 0x00])),
    (0x5e56, bytes.fromhex('c598209001400002 02'.replace(' ', '')), bytes([0xc5, 0x98]) + (0x9000 + 16 * TIME).to_bytes(2, 'little') + bytes([0x01]) + (8 * 16).to_bytes(2, 'little') + bytes([0x02, 0x02])),
]


def cells_for(text: str) -> int:
    return (narrow.width(text) + 1 + 7) // 8


def draw_strip(data: bytearray, tiles: list[int], text: str, center=False) -> None:
    w = 8 * len(tiles)
    x = (w - narrow.width(text)) // 2 if center else 1
    raw = narrow.strip(len(tiles), [(text, max(x, 0))])
    for k, t in enumerate(tiles):
        data[16 * t:16 * t + 16] = raw[16 * k:16 * k + 16]


def blank_tiles(data: bytes, taken: set[int]) -> list[int]:
    return [i for i in range(len(data) // 16) if not any(data[16 * i:16 * i + 16]) and i not in taken]


def apply_screens(mods: dict, uses: dict) -> None:
    for sc in SCREENS:
        tkey, mkey = sc['tiles'], sc['map']
        tdata = mods.setdefault(tkey, bytearray(uses[tkey][0]['data']))
        base = 0x80 if uses[tkey][0]['dest'] == 0x8800 else 0
        mdata = None
        if mkey:
            mdata = mods.setdefault(mkey, bytearray(uses[mkey][0]['data']))
        pool = [t for t in blank_tiles(bytes(tdata), set(t for s in sc['strips'] for t in s.get('tiles', []))) if t in sc.get('free', range(0))]
        for st in sc['strips']:
            if st.get('alloc'):
                n = cells_for(st['text'])
                st['tiles'], pool = pool[:n], pool[n:]
                if len(st['tiles']) < n:
                    raise SystemExit(f"{sc['name']}: no blank tiles left for {st['text']!r}")
            if narrow.width(st['text']) > 8 * len(st['tiles']) - 1 and not st.get('alloc'):
                raise SystemExit(f"{sc['name']}: {st['text']!r} is {narrow.width(st['text'])}px in {len(st['tiles'])} cells")
            if narrow.width(st['text']) > 8 * len(st['tiles']) - 1:
                raise SystemExit(f"{sc['name']}: {st['text']!r} too wide")
            draw_strip(tdata, st['tiles'], st['text'], st.get('center', False))
            if mdata is not None and 'at' in st:
                r, c = st['at']
                for k in range(st['old']):
                    mdata[r * 32 + c + k] = sc['blank']
                for k, t in enumerate(st['tiles']):
                    mdata[r * 32 + c + k] = base + t
        if mdata is not None:
            for r, c in sc.get('clear', []):
                mdata[r * 32 + c] = sc['blank']
            for r, c, t in sc.get('cells', []):
                mdata[r * 32 + c] = base + t


# Location menu ("where to go"): its tiles (128, to 0x8800 in VRAM bank 1, ink = 0 on 0xff) and its tilemap are loaded through
# 3-byte table entries (lo, hi, bank) in bank 1, so the static scan does not see them. One tile a character, with tiles
# shared between labels (し, な, に, グラウンド): English gets its own tiles for every cell, taken from the label tiles and the
# spare ones just after them (checked on screen). (label cell row, col, cells, text)
LOCATION_TILES = {'key': (0x46, 0x4001), 'entry': 0x5220}
LOCATION_MAP = {'key': (0x4c, 0x6e95), 'entry': 0x5456}
LOCATION_LABELS = [(3, 2, 5, 'Library'), (3, 10, 9, 'Baseball Field'), (5, 2, 4, 'Hall'), (5, 10, 4, 'Garden'),
                   (7, 2, 5, 'Field'), (7, 10, 6, 'Do Nothing'), (9, 2, 6, 'Tennis')]


def apply_location(rom: bytes, mods: dict, uses: dict) -> None:
    for spec, dest in ((LOCATION_TILES, 0x8800), (LOCATION_MAP, 0x9800)):
        bank, src = spec['key']
        data = lz.decompress(bytes(rom), bank * 0x4000 + src - 0x4000)[0]
        uses[spec['key']] = [{'data': data, 'dest': dest, 'de_at': spec['entry'], 'c_at': spec['entry'] + 2}]
    tiles = mods.setdefault(LOCATION_TILES['key'], bytearray(uses[LOCATION_TILES['key']][0]['data']))
    tmap = mods.setdefault(LOCATION_MAP['key'], bytearray(uses[LOCATION_MAP['key']][0]['data']))
    old = {tmap[r * 32 + c + k] - 0x80 for r, c, n, _ in LOCATION_LABELS for k in range(n)}
    pool = sorted(old | {i for i in range(max(old) + 1, max(old) + 1 + 12)})
    for r, c, n, text in LOCATION_LABELS:
        if narrow.width(text) > 8 * n - 1:
            raise SystemExit(f'location label {text!r} is {narrow.width(text)}px in {n} cells')
        raw = narrow.strip(n, [(text, 1)])
        for k in range(n):
            t = pool.pop(0)
            tiles[16 * t:16 * t + 16] = bytes(b ^ 0xff for b in raw[16 * k:16 * k + 16])
            tmap[r * 32 + c + k] = 0x80 + t


# Town map tiles, loaded through 3-byte table entries (lo, hi, bank) in bank 33. Each town has its own block, in a day and
# an evening palette order.
TOWN_BANK = 33
CHINA = ((0x4e, 0x7a1d), (0x4e, 0x6023))   # the Chinese restaurant's plaque (中華), lower half of tiles 0x74-0x77
# The salon's 美 sign: {block: (first tile, the block loaded after it when the sign runs on into it)}
SALON = {(0x4d, 0x5742): (0x2c, None), (0x50, 0x4001): (0x2c, None),
         (0x4f, 0x6cba): (0x6c, (0x4f, 0x6604)), (0x50, 0x45e3): (0x6c, (0x4f, 0x5348))}
TINY = {'C': ('###', '#..', '#..', '#..', '###'), 'H': ('#.#', '#.#', '###', '#.#', '#.#'), 'I': ('#', '#', '#', '#', '#'),
        'N': ('#..#', '##.#', '#.##', '#..#', '#..#'), 'A': ('.#.', '#.#', '###', '#.#', '#.#'), 'R': ('##.', '#.#', '##.', '#.#', '#.#')}


def tiny(word: str) -> list[str]:
    return ['.'.join(TINY[c][y] for c in word) for y in range(5)]


def put_pixel(data: bytearray, first: int, x: int, y: int, colour: int) -> None:
    """Set one pixel of a picture 16 tiles to a row, whose top left tile is `first`."""
    o = 16 * (first + x // 8 + 16 * (y // 8)) + 2 * (y % 8)
    bit = 0x80 >> (x % 8)
    for plane in (0, 1):
        data[o + plane] = data[o + plane] | bit if colour >> plane & 1 else data[o + plane] & ~bit


def get_pixel(data: bytes, first: int, x: int, y: int) -> int:
    o = 16 * (first + x // 8 + 16 * (y // 8)) + 2 * (y % 8)
    return data[o] >> (7 - x % 8) & 1 | (data[o + 1] >> (7 - x % 8) & 1) << 1


def town_block(rom: bytes, key: tuple, uses: dict) -> bytearray:
    """Unpack a town block and point `uses` at the table entries that load it."""
    bank, src = key
    data = bytearray(lz.decompress(rom, bank * 0x4000 + src - 0x4000)[0])
    table = rom[TOWN_BANK * 0x4000:(TOWN_BANK + 1) * 0x4000]
    entry, at = bytes((src & 0xff, src >> 8, bank)), []
    o = table.find(entry)
    while o >= 0:
        at.append(TOWN_BANK * 0x4000 + o)
        o = table.find(entry, o + 1)
    assert at, f'no town entry for {bank:02x}:{src:04x}'
    uses[key] = [{'data': bytes(data), 'de_at': a, 'c_at': a + 2} for a in at]
    return data


def apply_town(rom: bytes, mods: dict, uses: dict) -> None:
    rom = bytes(rom)
    for key in CHINA:
        data = mods[key] = town_block(rom, key, uses)
        rows = ['.' * 18] + ['.'.join(TINY[c][y] for c in 'CHINA').center(18, '.') for y in range(5)]
        for y, row in enumerate(rows):
            for i, ch in enumerate(row):
                x = 7 + i
                o = 16 * (0x74 + x // 8) + 2 * (y + 2)
                bit = 0x80 >> (x % 8)
                for plane in (0, 1):
                    data[o + plane] = data[o + plane] | bit if ch == '#' else data[o + plane] & ~bit
    for key, (first, after) in SALON.items():
        data = town_block(rom, key, uses)
        split = len(data)
        if after:
            data += town_block(rom, after, uses)
        face = get_pixel(data, first, 2, 7)
        for y in range(7, 18):                  # clear the glyph, then letter the sign
            for x in range(2, 15):
                put_pixel(data, first, x, y, face)
        for y, row in enumerate(tiny('HAIR')):
            for x, ch in enumerate(row):
                if ch == '#':
                    put_pixel(data, first, 2 + x, 10 + y, 2)
        mods[key] = data[:split]
        if after:
            mods[after] = data[split:]


def missed_loads(original: bytes, rom: bytes, mods: dict) -> list[str]:
    """Places that still load the Japanese copy of a redrawn block: `ld de,source` with `ld c,bank` right after it."""
    out = []
    for key in mods:
        if not all(isinstance(k, int) for k in key):
            continue
        bank, src = key
        for m in re.finditer(re.escape(bytes([0x11]) + src.to_bytes(2, 'little') + bytes([0x0e, bank])), original):
            at = m.start()
            if rom[at:at + 5] == original[at:at + 5]:
                out.append(f'{bank:02x}:{src:04x} at {at // 0x4000:02x}:{at % 0x4000 + (0x4000 if at >= 0x4000 else 0):04x}')
    return out


def apply(rom: bytearray, qol=(), mark: bool = False) -> dict:
    original = bytes(rom)
    blocks, _, _ = static_scan.blocks(original)
    uses = {}
    for b in blocks:
        uses.setdefault((b['bank'], b['src']), []).append(b)
    mods = {}
    for key, labels in SPEC.items():
        data = mods.setdefault(key, bytearray(uses[key][0]['data']))
        for first, cells, text in labels:
            data[16 * first:16 * (first + cells)] = narrow.strip(cells, [(text, 1)])
    for key, src, dst in COPIES:
        mods[key][16 * dst:16 * dst + 16] = mods[key][16 * src:16 * src + 16]
    apply_screens(mods, uses)
    apply_makeup(rom, mods, uses)
    apply_location(rom, mods, uses)
    apply_town(rom, mods, uses)
    import nameentry
    nameentry.apply(rom, mods, uses)
    import sched
    sched.apply(rom, mods, uses)
    import scenes
    scenes.apply(rom, mods, uses)
    import title
    title.apply(rom, mods, uses)
    import notice
    notice.apply(mods, uses)
    import demo
    demo.apply(rom, mods, uses)
    import friends
    friends.apply(rom, mods, uses)
    import lists
    lists.apply(rom, mods, uses)
    import months
    months.apply(rom, STATUS_MONTH)
    import nameslots
    nameslots.apply(rom)
    extra = {}
    if 'heroine-hair' in qol:
        import hair
        extra = hair.apply(rom, mods, uses)
    for at, old, new in CODE:
        if bytes(rom[at:at + len(old)]) != old:
            raise SystemExit(f'CODE patch at {at:#x}: unexpected bytes {bytes(rom[at:at + len(old)]).hex()}')
        rom[at:at + len(new)] = new
    import jp_scan
    leftovers = jp_scan.leftovers({k: mods.get(k, u[0]['data']) for k, u in uses.items() if u[0].get('dest', 0x8000) < 0x9800})
    if mark:
        jp_scan.mark(leftovers, mods, uses)
    banks = iter(GFX_BANKS)
    bank, used = next(banks), 1
    for key, data in mods.items():
        stream = lz.compress(bytes(data))
        if used + len(stream) > 0x4000:
            bank, used = next(banks), 1
        at = bank * 0x4000 + used
        rom[at:at + len(stream)] = stream
        cpu = 0x4000 + used
        for u in uses[key]:
            rom[u['de_at']:u['de_at'] + 2] = cpu.to_bytes(2, 'little')
            rom[u['c_at']] = bank
        used += len(stream)
    if missed := missed_loads(original, rom, mods):
        raise SystemExit('redrawn blocks still loaded in Japanese somewhere: ' + ', '.join(missed))
    return {'blocks': len(mods), 'leftovers': leftovers, **extra}
