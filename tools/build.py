#!/usr/bin/env python3
"""Build the English ROM from your own copy of the game (nothing is downloaded or published).

Put the original ROM (md5 d01e66fa8d96d2c6b1fd029856d7c14b) in roms/, then:

    python3 tools/build.py

The English ROM is written to build/oshare-en.gbc. `--qol heroine-hair` and `--qol no-repeats` (optional, see the README) write
build/oshare-en-hair.gbc, oshare-en-no-repeats.gbc or, together, oshare-en-hair-no-repeats.gbc instead. `--test-bedroom` swaps in three test lines for the bedroom scene.
"""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'text'))
sys.path.insert(0, str(ROOT / 'tools' / 'gfx'))
sys.path.insert(0, str(ROOT / 'tools' / 'rom'))
import english, insert, jp_scan, layout, redraw, repeats, vwf  # noqa: E402

ORIG_MD5 = 'd01e66fa8d96d2c6b1fd029856d7c14b'
UNKNOWN_WINDOWS = 157    # only ever goes down; these are held to the narrowest dialogue window
OUT = ROOT / 'build' / 'oshare-en.gbc'
QOL = {'heroine-hair': '-hair', 'no-repeats': '-no-repeats'}   # option: what it adds to the file name

TEST_BOXES = ['Yawn... Is it morning already?', 'I was so busy moving yesterday that I slept in!',
              'Okay, time to get dressed and go!']
TEST_BEDROOM = '||'.join('|'.join(english.wrap(b)) for b in TEST_BOXES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--test-bedroom', action='store_true')
    ap.add_argument('--qol', action='append', default=[], choices=list(QOL), help='optional changes, any number of them (see README)')
    ap.add_argument('--mark-leftovers', action='store_true', help='test ROM build/oshare-marks.gbc: tiles that still hold Japanese become markers')
    a = ap.parse_args()
    roms = sorted((ROOT / 'roms').glob('*.gbc'))
    if not roms:
        sys.exit('No ROM found: copy your dump of Kisekae Series 2: Oshare Nikki (.gbc) into roms/ (see README, Requirements).')
    ORIG = roms[0]
    if hashlib.md5(ORIG.read_bytes()).hexdigest() != ORIG_MD5:
        sys.exit(f'{ORIG.name} is not the expected dump (md5 {ORIG_MD5}); see README, Requirements.')
    if not insert.DUMP.exists():   # the Japanese script is read from your ROM, never shipped
        subprocess.run([sys.executable, '-I', str(ROOT / 'tools' / 'text' / 'dump_script.py')], check=True)
    out = OUT.with_name('oshare-en' + ''.join(name for key, name in QOL.items() if key in a.qol) + '.gbc')
    if a.mark_leftovers:
        out = OUT.with_name('oshare-marks.gbc')
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)   # a build that stops leaves no ROM behind to be played by mistake
    rom = bytearray(ORIG.read_bytes())
    english.patch_font(rom)
    vwf.patch(rom, english.widths())
    if a.test_bedroom:
        base = 28 * 0x4000 - 0x4000
        raw = english.encode(TEST_BEDROOM)
        rom[base + 0x7c00:base + 0x7c00 + len(raw)] = raw      # free tail of bank 28
        rom[base + 0x7a36:base + 0x7a38] = (0x7c00).to_bytes(2, 'little')   # table 28:7a36 word 0
    script = insert.load_script()
    dump = json.loads(insert.DUMP.read_text())
    faults, unknown = layout.check(ORIG.read_bytes(), dump, script)
    if faults:
        sys.exit(f'{len(faults)} lines do not fit the window they are drawn in:\n' + '\n'.join(f'  {k}: {why}' for k, why in faults.items()))
    if len(unknown) > UNKNOWN_WINDOWS:
        sys.exit(f'{len(unknown)} lines are in windows nobody has measured (was {UNKNOWN_WINDOWS}): run tools/emu/playall.py')
    print(f'{len(script)} lines checked, {len(unknown)} of them in windows not measured yet')
    print(insert.apply(rom, dump, script))
    drawn = redraw.apply(rom, a.qol, a.mark_leftovers)
    found = drawn.pop('leftovers')
    print(drawn)
    if new := jp_scan.unexplained(found):
        sys.exit('Japanese letters left in the graphics (redraw them, or explain them in tools/gfx/jp_scan.py):\n  ' + '\n  '.join(new))
    if a.mark_leftovers:
        (out.with_suffix('.json')).write_text(json.dumps([[*map(str, k), {f'{t:02x}': c for t, c in v.items()}] for k, v in sorted(found.items(), key=lambda kv: str(kv[0]))]))
    if 'no-repeats' in a.qol:
        repeats.apply(rom)
    insert.fix_checksum(rom)
    out.write_bytes(rom)
    print(out, hashlib.md5(rom).hexdigest())


main()
