"""Optional `--qol heroine-hair`: give every picture of the heroine the standing sprite's brown hair.

All edits are to the game's LZ data (lz.py):
- text-box face: every palette block holding the face colours gets a brown palette in the unused BG slot 7, and every
  attribute map that shows the face points its cells there (the mouth and collar cells keep the original palette);
- expression sprites (eyes and brows laid over the face): moved to a brown copy of their palette in the unused OBJ
  slot 7; the mouth sprites keep theirs, so the lips stay pink;
- walking sprite: its one hair-and-dress colour becomes the hair brown;
- Compact (makeup) portrait: its two hair colours become the standing sprite's two.
Screens are found by their contents: the face is a fixed block of 4 x 5 tile numbers in a tile map, and its attribute
map is the next stream (or named by the same loader code).
"""
import lz
import static_scan


def words(*w):
    return b''.join(x.to_bytes(2, 'little') for x in w)


FACE_PAL = words(0x7fff, 0x3e9f, 0x28da, 0x0007)
BROWN_PAL = words(0x7fff, 0x1a17, 0x010f, 0x0045)
FACE_ROWS = [bytes.fromhex(h) for h in ('989a9c9e', '84868587', '898b8d8f', '91939597', '999b9d9f')]
FACE_CELLS = [(r, c) for r in range(5) for c in range(4) if not (r == 4 and c in (1, 2))]
# Sprite palette blocks holding the face colours (beside the BG blocks of the screens whose face changes expression).
EYE_PALS = ((0x4b, 0x47bf), (0x53, 0x426d), (0x5c, 0x7c53))
EYE_PAL = words(0x7fff, 0x7fff, 0x010f, 0x0045)          # the original slot 2 with brown for its pink and dark
# The expression sprites: 9 frame pointers in bank 4, each a list of (dy, dx, tile, attr) ending in 0x80.
FRAMES, N_FRAMES, MOUTH_DY = (0x04, 0x4001), 9, 0x0e
WALK = (0x50, 0x5b62)
# Those screens copy only sprite palettes 1-2 out of the block: bank 0 0x0e46 unpacks it to c4f1, then copies the range.
# A call put in front of the copy also takes slot 7 (to its fade target, c278) when the buffer holds EYE_PAL there.
COPY_CALL, HOOK = 0x0e55, 0x3f40              # `ld hl,c4f1` after the unpack; free space in bank 0
HOOK_CODE = bytes.fromhex('fa2dc5 fe0f 2015 fa2ec5 fe01 200e 2129c5 1178c2 0608 2a 12 13 05 20fa 21f1c4 c9'.replace(' ', ''))
COMPACT = (0x4d, 0x6306, 0x6c3f)      # bank, first palette block, end of the run of blocks


def off(bank, addr):
    return bank * 0x4000 + addr - 0x4000


def key_of(pos):
    return pos // 0x4000, pos % 0x4000 + 0x4000


def stream(rom, pos):
    """-> (data, end) for a believable stream at pos, else None."""
    size = rom[pos] | rom[pos + 1] << 8
    if size not in (64, 160, 256, 576):
        return None
    try:
        data, end = lz.decompress(rom, pos)
    except (IndexError, ValueError):
        return None
    return (data, end) if end - pos <= size + 8 else None


def face_at(data):
    k = data.find(FACE_ROWS[0])
    if k < 0 or k % 32 or k + 4 * 32 + 4 > len(data):
        return None
    return k if all(data[k + 32 * r:k + 32 * r + 4] == row for r, row in enumerate(FACE_ROWS)) else None


def is_face_attr(data, k):
    return len(data) >= k + 4 * 32 + 4 and all(data[k + 32 * r + c] & 7 == 6 and not data[k + 32 * r + c] & 0x18
                                                 for r in range(5) for c in range(4))


def find(rom: bytes):
    """-> (palette keys {key: None}, attribute maps {key: face offset}, tile maps with a face but no attribute map)."""
    static = static_scan.blocks(rom)[0]
    pals, attrs, lonely = [], {}, []
    for pos in range(0x40 * 0x4000, 0x60 * 0x4000):
        s = stream(rom, pos)
        if not s:
            continue
        data, end = s
        if len(data) == 64:
            if data[48:56] == FACE_PAL:
                pals.append(key_of(pos))
            continue
        k = face_at(data)
        if k is None:
            continue
        partners = [key_of(end)]
        # the loader calls come in pairs (tiles to VRAM bank 0, then attributes to bank 1)
        for b in static:
            if (b['bank'], b['src']) == key_of(pos):
                partners += [(x['bank'], x['src']) for x in static if 0 < x['site'] - b['site'] <= 32 and x['dest'] == b['dest']]
        found = False
        for p in partners:
            t = stream(rom, off(*p))
            if t and len(t[0]) == len(data) and is_face_attr(t[0], k):
                attrs[p] = k
                found = True
        if not found:
            lonely.append(key_of(pos))
    return pals, attrs, lonely


def refs(rom: bytes, key: tuple[int, int], static: list) -> list[dict]:
    """Every place that names the stream: `ld de,addr` with `ld c,bank` beside it, or a 3-byte table entry."""
    bank, addr = key
    lo, hi = addr & 0xff, addr >> 8
    found = {b['de_at']: b['c_at'] for b in static if (b['bank'], b['src']) == key}
    pat = bytes((0x11, lo, hi))
    i = rom.find(pat)
    while i >= 0:
        if i + 1 not in found:
            for j in (i + 3, i - 2):
                if rom[j] == 0x0e and rom[j + 1] == bank:
                    found[i + 1] = j + 1
                    break
        i = rom.find(pat, i + 1)
    for table in (0x01, 0x02, 0x07, 0x08):       # the banks that hold graphics tables
        i = rom.find(bytes((lo, hi, bank)), table * 0x4000, (table + 1) * 0x4000)
        while i >= 0:
            found[i] = i + 2
            i = rom.find(bytes((lo, hi, bank)), i + 1, (table + 1) * 0x4000)
    return [{'de_at': de, 'c_at': c} for de, c in sorted(found.items())]


def patch_eye_sprites(rom: bytearray) -> int:
    assert rom[COPY_CALL:COPY_CALL + 3] == bytes.fromhex('21f1c4') and set(rom[HOOK:HOOK + len(HOOK_CODE)]) == {0xff}
    rom[COPY_CALL:COPY_CALL + 3] = bytes((0xcd, HOOK & 0xff, HOOK >> 8))
    rom[HOOK:HOOK + len(HOOK_CODE)] = HOOK_CODE
    base = off(*FRAMES)
    moved = set()
    for i in range(N_FRAMES):
        at = off(FRAMES[0], rom[base + 2 * i] | rom[base + 2 * i + 1] << 8)
        while rom[at] != 0x80:
            if rom[at] != MOUTH_DY and rom[at + 3] & 7 == 2:
                moved.add(at + 3)
            at += 4
    if len(moved) != 21:
        raise SystemExit(f'heroine-hair: expected 21 eye sprites, found {len(moved)}')
    for at in moved:
        rom[at] |= 7
    return len(moved)


def apply(rom: bytearray, mods: dict, uses: dict) -> dict:
    """Edit the streams into `mods` (redraw.py compresses them into free banks and repoints every reference)."""
    sprites = patch_eye_sprites(rom)
    rom = bytes(rom)
    static = static_scan.blocks(rom)[0]

    def edit(key):
        known = {u['de_at']: u for u in uses.get(key, [])}
        for u in refs(rom, key, static):
            known.setdefault(u['de_at'], u)
        if not known:
            raise SystemExit(f'heroine-hair: nothing names {key[0]:02x}:{key[1]:04x}')
        first = lz.decompress(rom, off(*key))[0]
        uses[key] = [dict({'data': first}, **u) for u in known.values()]
        return mods.setdefault(key, bytearray(first))

    pals, attrs, lonely = find(rom)
    if lonely:
        raise SystemExit(f'heroine-hair: face maps without attributes: {lonely}')
    spare = None
    for key in pals:
        slot7 = lz.decompress(rom, off(*key))[0][56:64]
        if slot7 != words(0x6fbf, 0x28da, 0x0932, 0x0066):
            continue                     # the command menu's block: it uses slot 7 and shows no face
        edit(key)[56:64] = BROWN_PAL
        spare = slot7
    assert spare
    for key, k in attrs.items():
        data = edit(key)
        for r, c in FACE_CELLS:
            data[k + 32 * r + c] = data[k + 32 * r + c] & 0xf8 | 7

    for key in EYE_PALS:
        data = edit(key)
        assert data[2 * 8 + 4:2 * 8 + 8] == words(0x28da, 0x0007), key
        data[7 * 8:8 * 8] = EYE_PAL

    walk = edit(WALK)
    walk[3 * 8 + 4:3 * 8 + 6] = words(0x010f)

    bank, addr, end = COMPACT
    compact = 0
    while addr < end:
        data, stop = lz.decompress(rom, off(bank, addr))
        if len(data) == 64:
            new = bytearray(data)
            for i in range(0, 64, 2):
                for old, to in ((0x00eb, 0x010f), (0x0844, 0x0045)):
                    if data[i:i + 2] == words(old):
                        new[i:i + 2] = words(to)
            if new != data:
                edit((bank, addr))[:] = new
                compact += 1
        addr = stop % 0x4000 + 0x4000
    return {'face screens': len(attrs), 'eye sprites': sprites, 'compact palettes': compact}
