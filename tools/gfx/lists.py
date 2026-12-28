"""List rows drawn by code from tile numbers: the fabric prints (dresser), the accessory kinds and the page hints (Items
screen) and the save slots' "Style Points" label. Applied by redraw.apply.

The rows are plain ff-terminated tile numbers in the code banks. The Japanese labels share tiles, so none can be redrawn in
place: every label is lettered again into the tiles the rows leave free, and equal tiles are used once ("Marble A" and
"Marble B" share theirs).
"""
import narrow

PRINTS = (0x59, 0x4c1e)
PRINT_ROWS = {                                  # bank 7, 7 cells each
    '0001d0d0d0d0d0': 'Plain', '0203040506d0d0': 'Falling Star', '0708d0d0d0d0d0': 'Flowers', '090a0b0cd0d0d0': 'Arabesque',
    '0d0e0f1011d0d0': 'Round Dots', '1213141516d0d0': 'Marble A', '1718191a1b1cd0': 'Sand Edge', '1d1e1fd0d0d0d0': 'Desert',
    '2021222324d0d0': 'Marble B', '2526272829d0d0': 'Polka Dot A', '2a2b2c2d2ed0d0': 'Polka Dot B', '2f30313233d0d0': 'Check A',
    '3435363738d0d0': 'Check B', '393a3b3c3d3e3f': 'Red Snake', '40414243d0d0d0': 'Fire', '4445464748494a': 'Checkered',
    '4b4c4d4e4f50d0': 'Sequins', '515253d0d0d0d0': 'Star', '545556575859d0': 'Tiny Flowers', '5a5b5c5d5ed0d0': 'Rainbow',
    '5f60d0d0d0d0d0': 'Wisteria'}
PRINT_POOL = [*range(0x00, 0x61), *range(0x63, 0x70)]     # 61 and 62 are the arrows

ITEMS = (0x4c, 0x72b7)
ITEM_ROWS = {                                   # banks 4 and 8, 6 or 7 cells
    '3a183c3d3ed0': 'Hairband', '262728292a2b': 'Headband', '3f18717273d0': 'Hair Tie', '747576777879': 'Snap Clip',
    '1c1d1e1f20d0': 'Earrings', '7a187cd0d0d0': 'Studs', '2122232425d0': 'Necklace', '7d242524222d': 'Bracelet',
    '2c242524222d': 'Bracelet', '2e2f30d0d0d0': 'Watch', '313233d0d0d0': 'Ring',
    '3b707b1e252d': 'Next list', '7e7f7b1e252d': 'Prev list'}
ITEM_POOL = [*range(0x1c, 0x34), 0x3a, 0x3b, *range(0x3c, 0x40), *range(0x50, 0x58), *range(0x70, 0x80)]   # 50-57 are blank and unmapped here

SAVE = (0x59, 0x4f3c)
SAVE_ROW, SAVE_TILES = '0405060708090a0b', range(0x34, 0x3c)   # bank 2 names them 04-0b (tiles from 0x8d00)

# The slot's date was "4月 1しゅう" over "（月よう）", one tile for the weekday. Now "Apr" over "Week 1 Mon": "Week" goes
# into the 8x8 slot map, the number addresses move, a small routine writes the weekday's two tiles and months.py the month.
SAVE_MONTHS = (1, 7)                                # two places a slot, filled in by months.py
SAVE_WEEK, SAVE_DAYS = 4, 0x20       # places in the block; its tile 0 is number 0xd0
DAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
SAVE_DAY_CODE = 0x7b00                               # bank 2, in the empty run 7a6a-7fff


def save_date(rom: bytearray, tiles: bytearray) -> None:
    def at(addr: int) -> int:
        return 0x8000 + addr - 0x4000

    def swap(addr: int, old: str, new: bytes) -> None:
        o = at(addr)
        if rom[o:o + len(new)] != bytes.fromhex(old):
            raise SystemExit(f'save date: 02:{addr:04x} is not what it was')
        rom[o:o + len(new)] = new

    tiles[16 * 1:16 * 15] = bytes(16 * 14)           # the old letters and weekday kanji
    for place, cells, text in ((SAVE_WEEK, 3, 'Week'), *((SAVE_DAYS + 2 * i, 2, d) for i, d in enumerate(DAYS))):
        if cells_for(text) > cells and narrow.width(text) > 8 * cells:
            raise SystemExit(f'save date: {text!r} is wider than {cells} cells')
        raw = narrow.strip(cells, [(text, 0)])
        if any(raw[16 * c + 14] | raw[16 * c + 15] for c in range(cells)):
            raise SystemExit(f'save date: {text!r} has no room to move down')
        # one pixel down, onto the numbers' baseline
        tiles[16 * place:16 * (place + cells)] = b''.join(bytes(2) + raw[16 * c:16 * c + 14] for c in range(cells))
    swap(0x76e8, 'd0d0d8d0d0d4d5d6', bytes([0xd0] * 8))
    swap(0x76f8, 'd0edd0d7d6eed0d0', bytes.fromhex('d4d5d6d0d0d0d0d0'))
    swap(0x76cc, '00', b'\xff')                      # an empty slot says "Empty", on one row
    swap(0x7514, '218598', bytes.fromhex('21c598'))  # week number, down to the second row
    swap(0x762e, '218f98', bytes.fromhex('21cf98'))
    call = bytes([0xcd, SAVE_DAY_CODE & 0xff, SAVE_DAY_CODE >> 8]) + bytes(5)
    swap(0x7506, '21c398fae9cfc6d8f5cdc109f177', bytes.fromhex('21c798fae9cf') + call)
    swap(0x7620, '21cd98faf4cfc6d8f5cdc109f177', bytes.fromhex('21d198faf4cf') + call)
    # add a / add first / push af / wait / pop af / ld (hl+),a / inc a / push af / wait / pop af / ld (hl),a / ret
    code = bytes([0x87, 0xc6, 0xd0 + SAVE_DAYS]) + bytes.fromhex('f5cdc109f1223cf5cdc109f177c9')
    space = rom[at(SAVE_DAY_CODE):at(SAVE_DAY_CODE) + len(code)]
    if len(set(space)) != 1:
        raise SystemExit('save date: the routine\'s space is in use')
    rom[at(SAVE_DAY_CODE):at(SAVE_DAY_CODE) + len(code)] = code

# Page hints of the shop lists, Outfits and the mail list. The arrows are 74-75 and 78-79; the Japanese shared 7c-7f
# ("のリスト") between both rows. "Next list" takes five tiles, so 7f is free for the end of "Prev"; " list" is still shared.
PAGE_BLOCKS = [*((0x53, a) for a in (0x6306, 0x4d6c, 0x54b3, 0x4610, 0x5b9d)), (0x5c, 0x59a1), (0x5c, 0x4d69)]
PAGE_ROWS = 0x22 * 0x4000 + 0xe80


def page_hints(rom: bytearray, block) -> None:
    nxt, prv = narrow.strip(5, [('Next list', 0)]), narrow.strip(5, [('Prev list', 0)])
    if nxt[48:] != prv[48:]:
        raise SystemExit('page hints: "list" does not fall on the same tiles after "Prev" and "Next"')
    for key in PAGE_BLOCKS:
        b = block(key)
        b[16 * 0x76:16 * 0x78], b[16 * 0x7a:16 * 0x7f], b[16 * 0x7f:16 * 0x80] = prv[:32], nxt, prv[32:48]
    if rom[PAGE_ROWS:PAGE_ROWS + 16] != bytes.fromhex('747576777c7d7e7f78797a7b7c7d7e7f'):
        raise SystemExit('page hint rows not found')
    rom[PAGE_ROWS:PAGE_ROWS + 16] = bytes.fromhex('747576777f7d7ed078797a7b7c7d7ed0')


def cells_for(text: str) -> int:
    return (narrow.width(text) + 1 + 7) // 8


def letter(rom: bytearray, tiles: bytearray, banks, rows: dict, pool: list[int]) -> None:
    pool, made = list(pool), {}
    before = bytes(rom)             # a new row can equal another label's old one, so rows are looked up in the ROM as it was
    for old, text in rows.items():
        row = bytes.fromhex(old)
        n = cells_for(text)
        if n > len(row):
            raise SystemExit(f'list label {text!r} needs {n} cells, has {len(row)}')
        raw = narrow.strip(n, [(text, 1)])
        new = []
        for k in range(n):
            tile = raw[16 * k:16 * k + 16]
            if not any(tile):
                new.append(0xd0)
                continue
            if tile not in made:
                if not pool:
                    raise SystemExit(f'list labels: no tiles left for {text!r}')
                made[tile] = pool.pop(0)
                need = 16 * (made[tile] + 1)
                tiles.extend(bytes(max(0, need - len(tiles))))
            new.append(made[tile])
        row_new, found = bytes(new) + bytes([0xd0]) * (len(row) - n), 0
        for bank in banks:
            lo, hi = bank * 0x4000, (bank + 1) * 0x4000
            i = before.find(row + b'\xff', lo, hi)
            while i != -1:
                rom[i:i + len(row)] = row_new
                found += 1
                i = before.find(row + b'\xff', i + 1, hi)
        if not found:
            raise SystemExit(f'list row {old} ({text}) not found')
    for tile, t in made.items():
        tiles[16 * t:16 * t + 16] = tile


# Name lists beside her picture (outfits, shoes, hats...): windows 10-17 give a name nine cells (72 px), and a longer one ran into the
# next name's first tile. Column 11 is empty on every such screen, so a name gets ten cells.
NAME_WINDOWS, NAME_CELLS = range(10, 18), 10
NAME_MAPS = [(0x5b, 0x6c25), (0x53, 0x6d42), (0x53, 0x6db6), (0x53, 0x6e2e), (0x53, 0x6eaf), (0x53, 0x5794), (0x5e, 0x5876)]
NAME_CLEARS = (0x8e2d4, 0x8e2e6, 0x8e2fa)       # bank 23: `ld de,9000 / ld bc,0480`, the tiles of eight names


def widen_names(rom: bytearray, block) -> None:
    for i, window in enumerate(NAME_WINDOWS):
        at = 0x5dab + 9 * window
        assert bytes(rom[at + 2:at + 7]) == bytes([*(0x9000 + 0x90 * i).to_bytes(2, 'little'), 1, 0x90, 0]), f'window {window}'
        rom[at + 2:at + 7] = bytes([*(0x9000 + 16 * NAME_CELLS * i).to_bytes(2, 'little'), 1, 16 * NAME_CELLS, 0])
    for at in NAME_CLEARS:
        assert bytes(rom[at:at + 6]) == bytes.fromhex('110090018004'), f'clear at {at:#x}'
        rom[at + 3:at + 6] = bytes([1, *(16 * NAME_CELLS * len(NAME_WINDOWS)).to_bytes(2, 'little')])
    for key in NAME_MAPS:
        tmap, rows = block(key), 0
        for i in range(len(NAME_WINDOWS)):
            old = bytes([*range(9 * i, 9 * i + 9), 0xd0])
            at = tmap.find(old)
            if at >= 0:
                tmap[at:at + 10] = bytes(b | 0x80 for b in range(NAME_CELLS * i, NAME_CELLS * i + 10))   # marked, so no later row finds them
                rows += 1
        assert rows >= 3, f'name list {key}'
        for i, b in enumerate(tmap):
            if 0x80 <= b < 0xd0:
                tmap[i] = b & 0x7f


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    def block(key):
        return mods.setdefault(key, bytearray(uses[key][0]['data']))
    letter(rom, block(PRINTS), (7,), PRINT_ROWS, PRINT_POOL)
    letter(rom, block(ITEMS), (4, 8), ITEM_ROWS, ITEM_POOL)
    if rom.count(bytes.fromhex(SAVE_ROW), 0x8000, 0xc000) != 1:
        raise SystemExit('save slot label not found')
    block(SAVE)[16 * SAVE_TILES[0]:16 * (SAVE_TILES[-1] + 1)] = narrow.strip(len(SAVE_TILES), [('Style Points', 1)])
    save_date(rom, block(SAVE))
    page_hints(rom, block)
    widen_names(rom, block)
