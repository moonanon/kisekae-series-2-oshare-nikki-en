"""Find Japanese letters in screenshots: every 8x8 cell is compared with the shapes of the game's own kana and kanji.

    python3 -I tools/emu/jp_scan_shots.py build/drive/*/          # folders of screenshots, or single pictures

Prints each picture with leftover Japanese: row, column and the letters. Exit code 1 when any is found.
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / 'gfx'), str(HERE.parent / 'text')]
import jp_scan  # noqa: E402

KANA = jp_scan.glyphs(next((ROOT / 'roms').glob('*.gbc')).read_bytes())


def cell(px, x0: int, y0: int) -> str:
    rows = [[px[x0 + x, y0 + y] for x in range(8)] for y in range(8)]
    colours = {c for r in rows for c in r}
    if len(colours) != 2:
        return ''
    for ink in colours:
        bits = [sum(0x80 >> x for x in range(8) if r[x] == ink) for r in rows]
        while not bits[0]:
            bits = bits[1:] + [0]
        while not any(b & 0x80 for b in bits):
            bits = [b << 1 & 0xff for b in bits]
        if (ch := KANA.get(bytes(bits), '')) and ch not in jp_scan.SAME:
            return ch
    return ''


def scan(path: Path) -> list[tuple[int, int, str]]:
    im = Image.open(path).convert('RGB')
    if im.size != (160, 144):
        return []
    px = im.load()
    return [(r, c, ch) for r in range(18) for c in range(20) if (ch := cell(px, 8 * c, 8 * r))]


def main() -> None:
    files = []
    for a in map(Path, sys.argv[1:]):
        files += sorted(p for p in a.glob('*.png') if p.name != 'sheet.png') if a.is_dir() else [a]
    found, seen = 0, set()
    for f in files:
        rows = {}
        for r, c, ch in scan(f):
            rows.setdefault(r, []).append((c, ch))
        text = ' / '.join(f'r{r}c{v[0][0]} ' + ''.join(ch for _, ch in v) for r, v in rows.items())
        if text and text not in seen:
            seen.add(text)
            found += 1
            single = all(len(v) == 1 for v in rows.values())
            print(f'{f.parent.name}/{f.name}: {text}' + ('   (single letters: look at the picture)' if single else ''))
    print(f'{len(files)} pictures, {found} different with Japanese on them')
    sys.exit(1 if found else 0)


if __name__ == '__main__':
    main()
