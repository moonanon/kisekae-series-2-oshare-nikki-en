#!/usr/bin/env python3
"""Play every event of the game's own debug picker and report what was drawn, in which window.

    python3 -I tools/emu/playall.py                      # every event, first choice each time
    python3 -I tools/emu/playall.py --events 0-59 --pick 1

Builds a debug copy of the newest English ROM in build/play-all/ (never published), plays the events side by side in
Mesen's headless runner and writes one log per event plus report.json: {string key: [[cells, rows], ...]}. Prints events
that showed no text, ran into the frame limit or left no log, and how much of the script was reached.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / 'build' / 'play-all'
STATE = REPO / 'reference' / 'emu' / 'states' / 'dbgpick.mss'     # the event picker, before a choice is made
EVENTS, EVENT_TABLE = 0, 0x46ed


def event_count(rom: bytes) -> int:
    """Entries of the picker's table: small event numbers, so the first word above 0x7ff ends it."""
    n = 0
    while rom[EVENT_TABLE + 2 * n + 1] < 8:
        n += 1
    return n


def play(job) -> tuple[int, str]:
    event, rom, log, pick, limit, marks = job
    env = {**os.environ, 'PM_STATE': str(STATE), 'PM_EVENT': str(event), 'PM_OUT': str(log), 'PM_PICK': str(pick),
           'PM_MAX': str(limit), 'PM_TIMEOUT': '120', 'PM_MARKS': str(log.with_suffix('.marks')) if marks else ''}
    subprocess.run([str(HERE / 'mesen.sh'), str(HERE / 'playall.lua'), str(rom)], env=env, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return event, log.read_text() if log.exists() else ''


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--rom', default=str(REPO / 'build' / 'oshare-en.gbc'))
    ap.add_argument('--events', default='', help='FIRST-LAST (default: all)')
    ap.add_argument('--pick', type=int, default=0, help='0 = always the first choice, 1 = move the hand before each A')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 4) * 3 // 4))
    ap.add_argument('--limit', type=int, default=9000, help='frames before an event is given up')
    ap.add_argument('--marks', action='store_true', help='also write p<pick>-<event>.marks (marks.lua): leftover-Japanese markers, wrong colours on her face')
    a = ap.parse_args()
    if not STATE.exists():
        sys.exit(f'no {STATE.name}: save one with drive.py on a debug ROM (debug_rom.py), at the event picker')
    rom = bytearray(Path(a.rom).read_bytes())
    if rom[0x201] != 0x13:
        sys.exit(f'{a.rom}: not the expected game')
    rom[0x201] = 0x04
    n = event_count(rom)
    first, last = map(int, a.events.split('-')) if a.events else (0, n - 1)
    OUT.mkdir(parents=True, exist_ok=True)
    copy = OUT / f'debug-{os.getpid()}-{Path(a.rom).stem}.gbc'
    copy.write_bytes(rom)
    dump = json.loads((REPO / 'reference' / 'text' / 'jp-script.json').read_text())
    t0 = time.time()
    try:
        with ThreadPoolExecutor(a.jobs) as pool:
            logs = dict(pool.map(play, [(e, copy, OUT / f'p{a.pick}-{e:03d}.log', a.pick, a.limit, a.marks) for e in range(first, min(last, n - 1) + 1)]))
    finally:
        copy.unlink()
    ends = collections.Counter()
    for e, text in logs.items():
        end = text.rsplit('END ', 1)[1].split()[1] if 'END ' in text else 'NOLOG'
        ends[end] += 1
        if end in ('NOTEXT', 'NOLOG', 'LIMIT'):
            print(f'event {e}: {end}')
    seen, bad = collections.defaultdict(set), []
    for log in OUT.glob('p*-*.log'):           # every pass so far, so passes with other choices add up
        for ln in log.read_text().splitlines():
            if not ln.startswith('T '):
                continue
            _, _, b, c, cells, step, lines = ln.split()
            b, c = int(b, 16), int(c, 16)
            table = dump['index'].get(f'{b >> 4}:{b & 15}')
            words = dump['tables'][table]['pointers'] if table else []
            if c >= len(words) or words[c] == '0000':
                bad.append(f'{log.stem}: string {b:02x}:{c:02x} is not in the dump')
                continue
            seen[f"{dump['tables'][table]['bank']}:{words[c]}"].add((int(cells), -(-int(lines) // int(step))))
    (OUT / 'report.json').write_text(json.dumps({k: sorted(v) for k, v in sorted(seen.items())}))
    print('\n'.join(sorted(set(bad))))
    print(f"{len(logs)} events in {time.time() - t0:.0f} s: {dict(ends)}; {len(seen)} of {len(dump['strings'])} strings seen in all passes")
    sys.exit(1 if bad or ends['NOLOG'] else 0)


if __name__ == '__main__':
    main()
