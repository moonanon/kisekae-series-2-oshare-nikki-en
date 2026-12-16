#!/usr/bin/env python3
"""Which dumped strings has play reached? Reads every build/drive/*/text.log (drive.py --textlog) and compares it
with reference/text/jp-script.json and jp-orphans.tsv.

    /usr/bin/python3 -I tools/text/coverage.py

Prints counts, and every logged string that is NOT a table string (an orphan that the game does read; these prove the
orphan list holds live text and show the missing reference path).
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
data = json.loads((REPO / 'reference/text/jp-script.json').read_text())
orph = {l.split('\t')[0]: l.split('\t')[1] for l in (REPO / 'reference/text/jp-orphans.tsv').read_text().splitlines()[1:]}
seen = set()
for log in (REPO / 'build/drive').glob('*/text.log'):
    for line in log.read_text().split('\n'):
        if line.strip():
            _, bank, ptr = line.split()
            seen.add(f'{int(bank)}:{ptr}')
known = seen & set(data['strings'])
print(f"{len(seen)} distinct strings selected in play: {len(known)} table strings of {len(data['strings'])}, "
      f"{len(seen - known)} not table strings")
for k in sorted(seen - known):
    print('  not in tables:', k, orph.get(k, '(not in the orphan list either)'))
