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
