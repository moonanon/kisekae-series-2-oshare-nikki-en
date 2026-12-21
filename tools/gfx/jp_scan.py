"""Find Japanese letters still in the built ROM's graphics.

    python3 -I tools/gfx/jp_scan.py [ROM]          # default build/oshare-en.gbc

Every LZ tile block the code loads is unpacked and each 8x8 tile compared with the shapes of the game's own kana and kanji
glyphs (dialogue font bank 64, menu font bank 40), whatever its colours. Prints block, tile numbers and the letters.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import charmap  # noqa: E402
import static_scan  # noqa: E402

FONTS = (0x100001, 0xa0e0c)
LETTERS = [*range(0x25, 0xc5), *range(0xd6, 0xe4)]
SAME = set('へヘリりべベぺペ一ノ')          # too plain, or the same in both kana


DATE = 'だいしゅうよ月火水木金土日'
NOT_MAPPED = 'the English label has its own tiles; no map or code names these any more'
# Leftovers that may stay, by block: (the letters, why). DATE may stay in any block: the date header is drawn from the
# English tiles of 4a:7e86 (sched.py). Checked in play with `build.py --mark-leftovers` and tools/emu/marks.lua.
ALLOWED = {
    (0x46, 0x4001): ('ニ', NOT_MAPPED),
    (0x46, 0x661c): ('おしャれ', 'the font of the game\'s own debug menu, which players cannot reach'),
    (0x4b, 0x5731): ('月だいしゅうのよていです', NOT_MAPPED),
    (0x4c, 0x72b7): ('ピのスブまえ', NOT_MAPPED),
    (0x4d, 0x71a1): ('めね', NOT_MAPPED),
    (0x53, 0x4d6c): ('こう', NOT_MAPPED),
    (0x56, 0x72fb): (DATE + 'ようびひょうじ', NOT_MAPPED),
    (0x56, 0x76d7): ('しゃれト', NOT_MAPPED),
    (0x59, 0x4c1e): ('はなもようレインボふじ', NOT_MAPPED),
    (0x59, 0x4f3c): ('め', NOT_MAPPED),
    (0x5b, 0x6af4): ('ブティックくつメイクアルバイトほか', NOT_MAPPED),
    (0x5b, 0x735e): ('をるひらガなカタカナけってい', NOT_MAPPED),
    (0x5b, 0x7898): ('ヲ', NOT_MAPPED),
    (0x5b, 0x7b66): ('を', NOT_MAPPED),
    (0x5d, 0x59b9): ('ロディ', NOT_MAPPED),
}


def shape(tile: bytes) -> bytes | None:
    """The tile's ink as 8 row bytes, trimmed to the top left; None for blank or more than two colours."""
    rows = [[tile[2 * y] >> (7 - x) & 1 | (tile[2 * y + 1] >> (7 - x) & 1) << 1 for x in range(8)] for y in range(8)]
    flat = sum(rows, [])
    colours = set(flat)
    if len(colours) != 2:
        return None
    ground = max(colours, key=flat.count)
    bits = [sum(0x80 >> x for x in range(8) if r[x] != ground) for r in rows]
    while not bits[0]:
        bits = bits[1:] + [0]
    while not any(b & 0x80 for b in bits):
        bits = [b << 1 & 0xff for b in bits]
    return bytes(bits)


def glyphs(original: bytes) -> dict[bytes, str]:
    out = {}
    for base in FONTS:
        for code in LETTERS:
            s = shape(original[base + 16 * code:base + 16 * code + 16])
            if s and sum(bin(b).count('1') for b in s) >= 6:
                out.setdefault(s, charmap.CHARS[code] or '?')
    return out


def hits(data: bytes, kana: dict[bytes, str]) -> dict[int, str]:
    return {i: kana[s] for i in range(len(data) // 16)
            if (s := shape(data[16 * i:16 * i + 16])) in kana and kana[s] not in SAME}


def leftovers(tiles: dict) -> dict:
    """{(bank, source): tile data} -> {(bank, source): {tile: letter}}."""
    kana = glyphs(next((ROOT / 'roms').glob('*.gbc')).read_bytes())
    return {k: h for k, d in tiles.items() if (h := hits(bytes(d), kana))}


def unexplained(found: dict) -> list[str]:
    """Leftovers that ALLOWED does not cover: the build stops on any."""
    out = []
    for key, tiles in found.items():
        letters = ''.join(tiles.values())
        if letters != DATE and letters != ALLOWED.get(key, ('',))[0]:
            name = ':'.join(k if isinstance(k, str) else f'{k:02x}' for k in key)
            out.append(f'{name} tiles ' + ' '.join(f'{t:02x}{c}' for t, c in tiles.items()))
    return out


def mark(found: dict, mods: dict, uses: dict) -> None:
    """Replace every leftover with a marker tile that tools/emu/marks.lua can find on screen (block number, tile)."""
    for n, (key, tiles) in enumerate(sorted(found.items(), key=lambda kv: str(kv[0]))):
        data = mods.setdefault(key, bytearray(uses[key][0]['data']))
        for t in tiles:
            data[16 * t:16 * t + 16] = bytes((0xa5, 0x5a, 0xc3, 0x3c, n, t)) + bytes(10)


def scan(rom: bytes, original: bytes) -> dict[tuple[int, int], list[tuple[int, str]]]:
    kana, out = glyphs(original), {}
    for b in static_scan.blocks(rom)[0]:
        if (b['bank'], b['src']) in out or b['dest'] >= 0x9800:
            continue
        d = b['data']
        hits = [(i, kana[s]) for i in range(len(d) // 16) if (s := shape(d[16 * i:16 * i + 16])) in kana and kana[s] not in SAME]
        out[b['bank'], b['src']] = hits
    return {k: v for k, v in out.items() if v}


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'build' / 'oshare-en.gbc'
    original = next((ROOT / 'roms').glob('*.gbc')).read_bytes()
    for (bank, src), hits in sorted(scan(path.read_bytes(), original).items()):
        print(f'{bank:02x}:{src:04x} {len(hits):3d}  ' + ' '.join(f'{i:02x}{c}' for i, c in hits[:40]))
