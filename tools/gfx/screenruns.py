"""List the label strips on a saved screen: runs of consecutively numbered BG tiles, with the LZ block and tile they come from.

    python3 -I tools/gfx/screenruns.py STATE [STATE...]     # states in reference/emu/states/, original ROM
"""
import glob, subprocess, sys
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


def find(tiles16):
    """-> [(bank, src, first tile)] where this exact run of 16-byte tiles occurs in a block."""
    key = b''.join(tiles16)
    out = []
    for (bank, src), b in uniq.items():
        d = b['data']; at = d.find(key)
        while at != -1:
            if at % 16 == 0:
                out.append((bank, src, at // 16, b['dest']))
            at = d.find(key, at + 1)
    return out


for st in sys.argv[1:]:
    name = f'sr_{st}'
    subprocess.run(['/usr/bin/python3', '-I', str(REPO / 'tools/emu/drive.py'), '--jp', '--base', st, '--frames', '5', 'none',
                    '--dump', 'vram', '--name', name], capture_output=True, cwd=REPO)
    v = open(REPO / f'build/drive/{name}/vram.bin', 'rb').read()
    b0, b1 = v[:0x2000], v[0x2000:]
    print('==', st)
    for mp in (0x1800, 0x1c00):
        for r in range(32):
            row = [(b0[mp + r * 32 + c], b1[mp + r * 32 + c]) for c in range(32)]
            c = 0
            while c < 20:
                t, a = row[c]
                if t not in (0xd0, 0x00) and not (a & 8):
                    s = c
                    while c + 1 < 32 and row[c + 1][0] == row[c][0] + 1 and not (row[c + 1][1] & 8):
                        c += 1
                    n = c - s + 1
                    if n >= 2:
                        def tile(i):
                            o = 0x1000 + (i if i < 128 else i - 256) * 16
                            return b0[o:o + 16]
                        tl = [tile(row[k][0]) for k in range(s, c + 1)]
                        f = find(tl)
                        src = ', '.join(f'{b:02x}:{a:04x}+{t:02x}' for b, a, t, d in f[:3]) or '-'
                        print(f'  map{mp:04x} r{r:2d} c{s:2d} tiles {row[s][0]:02x}-{row[c][0]:02x} ({n}) <- {src}')
                c += 1
