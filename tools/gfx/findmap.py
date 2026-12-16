"""Which LZ blocks built a saved screen's tilemap? Compares the BG map in VRAM with every block that decompresses to 0x9800/0x9c00.

    python3 -I tools/gfx/findmap.py STATE [STATE...]      # needs build/drive/sr_STATE/vram.bin (screenruns.py makes it)
Prints the best matches (share of equal bytes) for the tile map (VRAM bank 0) and the attribute map (bank 1).
"""
import glob, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import static_scan

rom = open(glob.glob(str(REPO / 'roms/*.gbc'))[0], 'rb').read()
blocks, _, _ = static_scan.blocks(rom)
uniq = {}
for b in blocks:
    uniq.setdefault((b['bank'], b['src']), b)
for st in sys.argv[1:]:
    v = open(REPO / f'build/drive/sr_{st}/vram.bin', 'rb').read()
    print('==', st)
    for mp in (0x1800, 0x1c00):
        for plane, name in ((v[:0x2000], 'tiles'), (v[0x2000:], 'attrs')):
            m = plane[mp:mp + 0x400]
            best = []
            for (bank, src), b in uniq.items():
                d = b['data']
                if not (0x9800 <= b['dest'] < 0xa000) or len(d) < 512:
                    continue
                n = min(len(d), 576)
                same = sum(1 for i in range(n) if d[i] == m[i + (b['dest'] - 0x9800 - (mp - 0x1800)) if 0 <= i + (b['dest'] - 0x9800 - (mp - 0x1800)) < 1024 else 0])
                best.append((same / 576, bank, src, b['dest'], len(d)))
            best.sort(reverse=True)
            for sc, bank, src, dest, n in best[:2]:
                if sc > 0.5:
                    print(f'  map{mp:04x} {name}: {bank:02x}:{src:04x} -> {dest:04x} ({n} bytes) match {sc:.0%}')
