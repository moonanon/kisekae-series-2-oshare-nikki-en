"""Pictures the scene scripts load by number, through the 3-byte table (lo, hi, bank) at 01:514e: the phone while a mail comes in, the
two pages of the season's record and the 14 pictures of her in a special outfit. Their labels are tiles (0x8800, VRAM bank 1).

The static scan does not see blocks loaded through a table, so apply() adds every entry to `uses`: the leftover-Japanese check then covers them.
An entry's map is 0x236 further on. The outfit pictures stand in a second table too (PAIR further on).
"""
import lz
import narrow

FIRST, LAST = 0x5223, 0x525c        # table entries of the pictures with labels (0x5220, the location menu, is in redraw.py)
MAPS, PAIR = 0x236, 0x11b
PHONE, RECORD, PLACES = 0x5229, 0x5223, 0x5226
OUTFITS = {0x5235: 'Gym Clothes', 0x5238: 'Tennis Wear', 0x523b: 'Cake Shop Uniform', 0x523e: 'Diner Uniform', 0x5241: 'Store Uniform',
           0x5244: 'Boutique', 0x5247: 'Model', 0x524a: 'Cami Dress', 0x524d: 'One-Piece Swimsuit', 0x5250: 'Bikini', 0x5253: 'Ski Wear',
           0x5256: 'Yukata', 0x5259: 'Kimono', 0x525c: 'School Uniform'}
SEASONS = ('Spring', 'Summer', 'Autumn')
TITLE = (1, 6)                      # the season in four cells, "Record" in four more
RECORD_LABELS = [(2, 4, 8, 'Style Points'), (4, 2, 2, 'Clothes'), (4, 10, 6, 'Cosmetics'), (6, 2, 3, 'Hats'), (6, 10, 4, 'Items'), (8, 2, 2, 'Shoes')]
# her jobs, rows of tile numbers written by bank 6 (eight cells and ff)
PLACE_ROWS = [(0x1896f, '938f9495', 'Cake Shop'), (0x18978, '969798999a', 'Diner'), (0x18981, '8b8c8d8e8f909192', 'Accessories'),
              (0x1898a, '868788898a', 'Boutique'), (0x18993, '9b9c9d', 'Model'), (0x1899c, '8b9e9f9d', 'Idol')]
# the code that writes summer or autumn over spring, one tile a cell: (offset, first old tile, season)
SEASON_SITES = {RECORD: ((0xe76c, 0xa9, 1), (0xe77e, 0xab, 2)), PLACES: ((0x187b8, 0xbd, 1), (0x187ca, 0xbf, 2))}
SEASON_CODE = 0x3f38                # bank 0, free: writes tiles A to A + 3 from HL on


def entry(rom: bytes, at: int) -> tuple[int, int]:
    return rom[at + 2], rom[at] | rom[at + 1] << 8


def load(rom: bytes, uses: dict) -> None:
    for at in range(FIRST, LAST + 1, 3):
        for where, dest in ((at, 0x8800), (at + MAPS, 0x9800)):
            key = entry(rom, where)
            if key not in uses:
                data = lz.decompress(rom, key[0] * 0x4000 + key[1] - 0x4000)[0]
                uses[key] = []
            else:
                data = uses[key][0]['data']
            for a in (where, where + PAIR) if entry(rom, where + PAIR) == key else (where,):
                uses[key].append({'data': data, 'dest': dest, 'de_at': a, 'c_at': a + 2})


class Picture:
    """One picture: draws labels into the tiles its map does not use (its old labels' tiles included)."""

    def __init__(self, rom, mods, uses, at):
        key, mkey = entry(rom, at), entry(rom, at + MAPS)
        self.tiles = mods.setdefault(key, bytearray(uses[key][0]['data']))
        self.map = mods.setdefault(mkey, bytearray(uses[mkey][0]['data']))
        self.blank, self.pool = self.map[0], []

    def free(self, tiles) -> None:
        self.pool += [t for t in tiles if t not in self.pool]

    def clear(self, row, col, cells) -> None:
        for k in range(cells):
            i = self.map[32 * row + col + k]
            if i != self.blank:
                self.free([i - 0x80])
                self.map[32 * row + col + k] = self.blank

    def free_blank(self) -> None:
        used = {b - 0x80 for b in self.map}
        self.free(t for t in range(len(self.tiles) // 16) if t not in used and not any(self.tiles[16 * t:16 * t + 16]))

    def draw(self, text, cells=0, x=1) -> list[int]:
        """-> the map codes of `text`, consecutive tiles."""
        n = cells or (narrow.width(text) + x + 7) // 8
        assert narrow.width(text) + x <= 8 * n, text
        self.pool.sort()
        first = next((t for t in self.pool if all(t + k in self.pool for k in range(n))), None)
        if first is None:
            raise SystemExit(f'scene picture: no tiles left for {text!r}')
        self.pool = [t for t in self.pool if not first <= t < first + n]
        self.tiles[16 * first:16 * (first + n)] = narrow.strip(n, [(text, x)])
        return [0x80 + first + k for k in range(n)]

    def put(self, row, col, codes) -> None:
        at = 32 * row + col
        assert all(b == self.blank for b in self.map[at:at + len(codes)]), f'label over the picture at {row},{col}'
        self.map[at:at + len(codes)] = bytes(codes)

    def wipe(self) -> None:
        """Blank the old label tiles nothing uses any more."""
        for i in self.pool:
            self.tiles[16 * i:16 * i + 16] = bytes(16)


def season_title(rom, pic: Picture, sites) -> None:
    row, col = TITLE
    pic.clear(row, col, 8)
    names = [pic.draw(s, 4) for s in SEASONS]
    pic.put(row, col, names[0] + pic.draw('Record', 4, 2))
    for at, old, season in sites:
        was = bytes((0x21, 0x26, 0x98, 0xcd, 0xc1, 0x09, 0x3e, old, 0x22, 0xcd, 0xc1, 0x09, 0x3e, old + 1, 0x77))
        assert bytes(rom[at:at + 15]) == was, f'season code at {at:#x}'
        rom[at:at + 15] = bytes((0x21, 0x26, 0x98, 0x3e, names[season][0], 0xcd, SEASON_CODE & 0xff, SEASON_CODE >> 8)) + bytes(7)


def apply(rom: bytearray, mods: dict, uses: dict) -> None:
    before = bytes(rom)
    load(before, uses)
    # ld d,4; loop: push af; call 09c1 (wait for VRAM); pop af; ld (hl+),a; inc a; dec d; jr nz,loop; ret
    code = bytes.fromhex('1604f5cdc109f1223c1520f6c9')
    assert all(b == 0xff for b in rom[SEASON_CODE:SEASON_CODE + len(code)]), 'season code space is not free'
    rom[SEASON_CODE:SEASON_CODE + len(code)] = code

    phone = Picture(before, mods, uses, PHONE)
    phone.clear(2, 3, 3)
    phone.clear(4, 3, 3)
    phone.free_blank()
    phone.put(2, 3, phone.draw('Mail'))
    phone.put(4, 3, phone.draw('Receiving'))
    phone.wipe()

    for at, text in OUTFITS.items():
        pic = Picture(before, mods, uses, at)
        row = next(r for r in range(18) if any(b != pic.blank for b in pic.map[32 * r + 2:32 * r + 5]))
        pic.clear(row, 2, 9)
        pic.free_blank()
        pic.put(row, 2, pic.draw(text))
        pic.wipe()

    page = Picture(before, mods, uses, RECORD)
    page.free([*range(0x00, 0x1a), *range(0x27, 0x60)])
    for row, col, old, _ in RECORD_LABELS:      # all of them first: they share tiles with each other and the title
        page.clear(row, col, old)
    season_title(rom, page, SEASON_SITES[RECORD])
    for row, col, _, text in RECORD_LABELS:
        page.put(row, col, page.draw(text))
    page.wipe()

    page = Picture(before, mods, uses, PLACES)
    page.free([*range(0x00, 0x20), *range(0x3b, 0x60)])
    season_title(rom, page, SEASON_SITES[PLACES])
    for at, old, text in PLACE_ROWS:
        old = bytes.fromhex(old)
        assert bytes(rom[at:at + 9]) == old + bytes([0xd0]) * (8 - len(old)) + b'\xff', f'job row at {at:#x}'
        codes = page.draw(text)
        rom[at:at + 8] = bytes(codes) + bytes([0xd0]) * (8 - len(codes))
    page.wipe()
