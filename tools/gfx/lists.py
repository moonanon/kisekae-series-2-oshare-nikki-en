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
    '707b1e252d': 'Next list', '7e7f7b1e252d': 'Prev'}
ITEM_POOL = [*range(0x1c, 0x34), 0x3a, *range(0x3c, 0x40), *range(0x60, 0x64), *range(0x70, 0x80)]   # 60-63 are blank and unmapped here

SAVE = (0x59, 0x4f3c)
SAVE_ROW, SAVE_TILES = '0405060708090a0b', range(0x34, 0x3c)   # bank 2 names them 04-0b (tiles from 0x8d00)


def cells_for(text: str) -> int:
    return (narrow.width(text) + 1 + 7) // 8


def letter(rom: bytearray, tiles: bytearray, banks, rows: dict, pool: list[int]) -> None:
    pool, made = list(pool), {}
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
            i = rom.find(row + b'\xff', lo, hi)
            while i != -1:
                rom[i:i + len(row)] = row_new
                found += 1
                i = rom.find(row + b'\xff', i + 1, hi)
        if not found:
            raise SystemExit(f'list row {old} ({text}) not found')
    for tile, t in made.items():
        tiles[16 * t:16 * t + 16] = tile


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    def block(key):
        return mods.setdefault(key, bytearray(uses[key][0]['data']))
    letter(rom, block(PRINTS), (7,), PRINT_ROWS, PRINT_POOL)
    letter(rom, block(ITEMS), (4, 8), ITEM_ROWS, ITEM_POOL)
    if rom.count(bytes.fromhex(SAVE_ROW), 0x8000, 0xc000) != 1:
        raise SystemExit('save slot label not found')
    block(SAVE)[16 * SAVE_TILES[0]:16 * (SAVE_TILES[-1] + 1)] = narrow.strip(len(SAVE_TILES), [('Style Points', 1)])
