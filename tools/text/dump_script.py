#!/usr/bin/env python3
"""Dump the Japanese script from the original ROM.

    /usr/bin/python3 -I tools/text/dump_script.py [--rom PATH]
    /usr/bin/python3 -I tools/text/dump_script.py --check [--rom PATH]

Writes reference/text/jp-script.json, jp-script.tsv and jp-orphans.tsv (gitignored). --check re-reads the ROM and the
JSON and verifies every table word, every string's raw bytes, the decode/encode round trip and the counts; it exits
non-zero naming the first failure.

How the game finds a string (bank 0 `0x10c3`): the scene passes B = group<<4 | table and
C = string index. Group table at 0x1122 (one word per group) -> 3-byte entries (word table address, ROM bank) -> word
table (little-endian CPU pointers, 2 bytes per string, in that bank) -> string ending in 0xff. A table has at most 256
words (C is 8-bit). Its length is found from the ROM: a slot word is valid while it points inside the bank to a string
start (the byte before it is 0xff), to another master table (a dummy/subtable pointer, kept as a 0 hole in `pointers`),
or to the address just past the table (the first string after the table). The longest valid prefix is the table; unlike
a naive "lowest pointer target" rule, this does not run into trailing strings or mistaken suffix/table pointers.

Locations are `bank:offset` (decimal bank, 4-digit lowercase hex CPU address in the 0x4000 window).
Text: glyph codes through tools/text/charmap.py (unmapped ones are `<XX>`); controls `{F5}` (line break), `{FD}` (wait
for button), `{FE}` (page/next), `{FA}`/`{FB}` (name inserts), `{F7}` (second glyph page), `{FF}` (end) and every other
byte >= 0xf0 as `{XX}`. The encoder is the exact inverse of the decoder.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charmap import CHARS, ENC  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ORIG_MD5 = 'd01e66fa8d96d2c6b1fd029856d7c14b'
ORIG_SIZE = 2097152
OUT_DIR = REPO / 'reference' / 'text'
JSON_OUT, TSV_OUT, ORPHAN_OUT = OUT_DIR / 'jp-script.json', OUT_DIR / 'jp-script.tsv', OUT_DIR / 'jp-orphans.tsv'

GROUP_TABLE = 0x1122
GROUPS = 16
LAST_GROUP_END = 0x1298
BANK = 0x4000
MAX_STRING = 700
MAX_TABLE = 256
CONTROLS = {0xF5, 0xF6, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE, 0xF7, 0xF4, 0xF8, 0xF0, 0xF1, 0xF2, 0xF3, 0xF9}
TEXT_CONTROLS = {0xF5, 0xFB, 0xFD, 0xFE}


def default_rom() -> Path:
    return next((REPO / 'roms').glob('*.gbc'))


def word(rom: bytes, a: int) -> int:
    return rom[a] | rom[a + 1] << 8


def fileoff(bank: int, cpu: int) -> int:
    return bank * BANK + (cpu - BANK)


def decode(raw: bytes) -> str:
    out = []
    for b in raw:
        if b >= 0xF0:
            out.append('{%02X}' % b)
        elif b < len(CHARS) and CHARS[b] is not None:
            out.append(CHARS[b])
        else:
            out.append('<%02X>' % b)
    return ''.join(out)


def encode(text: str) -> bytes:
    out = bytearray()
    i = 0
    while i < len(text):
        m = re.match(r'\{([0-9A-F]{2})\}|<([0-9A-F]{2})>', text[i:])
        if m:
            out.append(int(m.group(1) or m.group(2), 16))
            i += m.end()
        else:
            out.append(ENC[text[i]])
            i += 1
    return bytes(out)


def master_index(rom: bytes) -> list[dict]:
    """Every (group, table) slot of the text lookup, from the ROM."""
    starts = [word(rom, GROUP_TABLE + 2 * g) for g in range(GROUPS)]
    slots = []
    for g, s in enumerate(starts):
        end = starts[g + 1] if g + 1 < GROUPS else LAST_GROUP_END
        for k in range((end - s) // 3):
            a = s + 3 * k
            ptr, bank = word(rom, a), rom[a + 2]
            if not (BANK <= ptr < 0x8000 and 1 <= bank < 128):
                break  # the last group runs into code
            slots.append({'group': g, 'table': k, 'ptr': ptr, 'bank': bank, 'b': g << 4 | k})
    return slots


def read_table(rom: bytes, bank: int, ptr: int, master_targets: set[tuple[int, int]]) -> list[int]:
    """The words of one string table (CPU addresses; 0 = dummy/subtable slot)."""
    max_n = 0
    while max_n < MAX_TABLE:
        slot = ptr + 2 * max_n
        if not (BANK <= slot <= 0x7FFD):
            break
        w = word(rom, fileoff(bank, slot))
        if not (BANK <= w < 0x8000):
            break
        max_n += 1

    def valid_n(n: int) -> bool:
        if n <= 0:
            return False
        table_end = ptr + 2 * n
        for k in range(n):
            w = word(rom, fileoff(bank, ptr + 2 * k))
            if w == table_end or (bank, w) in master_targets:
                continue
            off = fileoff(bank, w)
            if rom[off - 1] == 0xFF:
                continue
            return False
        return True

    good = 0
    for n in range(1, max_n + 1):
        if valid_n(n):
            good = n
    if good == 0:
        raise ValueError(f'{bank}:{ptr:04x}: no valid table length')
    out = []
    for k in range(good):
        w = word(rom, fileoff(bank, ptr + 2 * k))
        out.append(0 if (bank, w) in master_targets else w)
    return out


def read_string(rom: bytes, bank: int, cpu: int) -> bytes:
    a = fileoff(bank, cpu)
    end = rom.find(b'\xff', a, a + MAX_STRING)
    if end < 0:
        raise ValueError(f'{bank}:{cpu:04x}: no end within {MAX_STRING} bytes')
    return rom[a:end + 1]


def build(rom: bytes) -> dict:
    slots = master_index(rom)
    master_targets = {(s['bank'], s['ptr']) for s in slots}
    tables: dict[str, dict] = {}
    strings: dict[str, dict] = {}
    warnings = []
    for s in slots:
        tkey = f"{s['bank']}:{s['ptr']:04x}"
        t = tables.get(tkey)
        if t is None:
            try:
                ptrs = read_table(rom, s['bank'], s['ptr'], master_targets)
            except ValueError as e:
                warnings.append(str(e))
                continue
            t = tables[tkey] = {'bank': s['bank'], 'address': f"{s['ptr']:04x}", 'slots': [],
                                'pointers': [f'{p:04x}' for p in ptrs]}
            for idx, p in enumerate(ptrs):
                if p == 0:
                    continue
                skey = f"{s['bank']}:{p:04x}"
                if not (BANK <= p < 0x8000):
                    warnings.append(f'{tkey}#{idx}: pointer {p:04x} outside the bank window')
                    continue
                if skey not in strings:
                    try:
                        raw = read_string(rom, s['bank'], p)
                    except ValueError as e:
                        warnings.append(str(e))
                        continue
                    strings[skey] = {'raw': raw.hex(), 'text': decode(raw), 'refs': []}
                strings[skey]['refs'].append(f'{tkey}#{idx}')
        t['slots'].append(f"{s['group']}:{s['table']}")
    index = {f"{s['group']}:{s['table']}": f"{s['bank']}:{s['ptr']:04x}" for s in slots}
    meta = {
        'rom_md5': ORIG_MD5,
        'slots': len(slots),
        'tables': len(tables),
        'table_words': sum(len(t['pointers']) for t in tables.values()),
        'dummy_slots': sum(t['pointers'].count('0000') for t in tables.values()),
        'strings': len(strings),
        'references': sum(len(v['refs']) for v in strings.values()),
        'warnings': warnings,
    }
    return {
        'meta': meta,
        'index': index,
        'tables': tables,
        'strings': dict(sorted(strings.items(), key=lambda kv: (int(kv[0].split(':')[0]), kv[0].split(':')[1]))),
    }


def orphans(rom: bytes, strings: dict, tables: dict) -> list[tuple[str, str]]:
    """Text-looking 0xff-terminated runs in the text banks that no table points at."""
    covered = bytearray(len(rom))
    for key, v in strings.items():
        bank, cpu = key.split(':')
        a = fileoff(int(bank), int(cpu, 16))
        n = len(v['raw']) // 2
        covered[a:a + n] = b'\x01' * n
    for key, t in tables.items():
        a = fileoff(t['bank'], int(t['address'], 16))
        n = 2 * len(t['pointers'])
        covered[a:a + n] = b'\x01' * n
    text_banks = sorted({t['bank'] for t in tables.values()})
    found = []
    for bank in text_banks:
        base = bank * BANK
        i = 0
        while i < BANK:
            if rom[base + i] == 0xFF or covered[base + i]:
                i += 1
                continue
            j = i
            while j < BANK and not covered[base + j]:
                j += 1
            p = i
            while p < j:
                if rom[base + p] == 0xFF:
                    p += 1
                    continue
                e = rom.find(b'\xff', base + p, base + j)
                if e < 0:
                    p += 1
                    continue
                seg = rom[base + p:e]
                if len(seg) >= 1 and all(b < 0xED or b in TEXT_CONTROLS for b in seg):
                    found.append((f'{bank}:{BANK + p:04x}', decode(seg + b'\xff')))
                p = e + 1 - base
            i = j
    return found


def write(data: dict, orph: list) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=False) + '\n')
    rows = ['key\trefs\ttext']
    for k, v in data['strings'].items():
        rows.append(f"{k}\t{len(v['refs'])}\t{v['text']}")
    TSV_OUT.write_text('\n'.join(rows) + '\n')
    ORPHAN_OUT.write_text('key\ttext\n' + '\n'.join(f'{k}\t{t}' for k, t in orph) + '\n')


def check(rom: bytes) -> None:
    data = json.loads(JSON_OUT.read_text())
    fresh = build(rom)
    if json.dumps(data, sort_keys=True) != json.dumps(fresh, sort_keys=True):
        sys.exit('FAIL: jp-script.json differs from a fresh dump of the ROM')
    master_targets = {(t['bank'], int(t['address'], 16)) for t in data['tables'].values()}
    n = 0
    for key, v in data['strings'].items():
        bank, cpu = key.split(':')
        raw = read_string(rom, int(bank), int(cpu, 16))
        if raw.hex() != v['raw']:
            sys.exit(f'FAIL raw bytes {key}')
        if encode(v['text']) != raw or decode(raw) != v['text']:
            sys.exit(f'FAIL round trip {key}')
        n += 1
    for key, t in data['tables'].items():
        for i, p in enumerate(t['pointers']):
            w = word(rom, fileoff(t['bank'], int(t['address'], 16) + 2 * i))
            if int(p, 16):
                if w != int(p, 16):
                    sys.exit(f'FAIL table word {key}#{i}')
                if (t['bank'], w) in master_targets:
                    sys.exit(f'FAIL table word {key}#{i} is a master table, not a string')
            elif (t['bank'], w) not in master_targets:
                sys.exit(f'FAIL dummy table word {key}#{i} is not a master table')
    refs = sum(len(v['refs']) for v in data['strings'].values())
    if refs != data['meta']['references'] or n != data['meta']['strings']:
        sys.exit('FAIL counts')
    orph = orphans(rom, data['strings'], data['tables'])
    exp_orph = 'key\ttext\n' + '\n'.join(f'{k}\t{t}' for k, t in orph) + '\n'
    if not ORPHAN_OUT.exists() or ORPHAN_OUT.read_text() != exp_orph:
        sys.exit('FAIL: jp-orphans.tsv differs from a fresh dump of the ROM')
    print(f"OK {n} strings, {refs} references, {len(data['tables'])} tables, "
          f"{data['meta']['table_words']} table words ({data['meta']['dummy_slots']} dummy), "
          f"{data['meta']['slots']} master slots; {len(data['meta']['warnings'])} warnings")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--rom', default='')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    path = Path(a.rom) if a.rom else default_rom()
    rom = path.read_bytes()
    if len(rom) != ORIG_SIZE or hashlib.md5(rom).hexdigest() != ORIG_MD5:
        sys.exit(f'{path} is not the original ROM (md5 {ORIG_MD5})')
    if a.check:
        check(rom)
        return
    data = build(rom)
    orph = orphans(rom, data['strings'], data['tables'])
    write(data, orph)
    m = data['meta']
    print(f"{m['slots']} slots -> {m['tables']} tables, {m['table_words']} table words ({m['dummy_slots']} dummy), "
          f"{m['strings']} unique strings, {m['references']} references; "
          f"{len(orph)} unreferenced text chunks; {len(m['warnings'])} warnings")
    for w in m['warnings'][:20]:
        print('  warning:', w)


if __name__ == '__main__':
    main()
