"""Insert the English script: relocate every table that has English into the free banks and repoint its master slots.

    from insert import apply; apply(rom_bytearray)           # used by tools/build.py

English lives in src/text/script-en.tsv: `bank:addr<TAB>text`, keyed by the Japanese string's address (see the dump).
A string with no single `|` and no `{@N}` is laid out automatically: boxes split on `||`, rows wrapped to 119 px (3 rows a box,
even rows, no lone short last word). Otherwise `|` is a line break (`{F5}{FE}`); the string's closing control codes (`{FD}{FE}`, `{FE}{FF}`, `{FF}`) are copied
from the Japanese. Other codes go in dump notation: `{FB}` name, `{F5}{FE}`, `<XX>` a raw glyph code; the rest is English letters (tools/text/english.py). `{@N}` pads with spaces to pixel column N
of the line (choice rows: the cursor sits at fixed columns). A table with any English is copied whole (words, then
every string, English or original) to a free bank at 0x4000 and its master entries are repointed; the old copy stays
untouched, so code that reads a string by address still finds it. Strings and tables share a bank, as the engine reads
both through one bank byte.
"""
import json
import re
from pathlib import Path

import english

ROOT = Path(__file__).resolve().parents[2]
DUMP = ROOT / 'reference' / 'text' / 'jp-script.json'
SCRIPT = ROOT / 'src' / 'text' / 'script-en.tsv'
GROUP_TABLE = 0x1122
FREE_BANKS = [*range(96, 120), 32, 43, 44, 45, 46, 47, 50, 51, 52, 87]   # all 0xff in the original; 120-127 belong to tools/gfx/redraw.py; byte 0x4000 of a bank is its own number: start at 0x4001
BANK = 0x4000


def fileoff(bank, cpu):
    return bank * BANK + cpu - BANK


def encode(text: str) -> bytes:
    out = bytearray()
    line_px = 0
    i = 0
    while i < len(text):
        m = re.match(r'\{@(\d+)\}', text[i:])
        if m:
            n = max((int(m.group(1)) - line_px + 1) // english.SPACE_PX, 0)
            out += bytes(n); line_px += english.SPACE_PX * n; i += m.end(); continue
        m = re.match(r'\{([0-9A-F]{2})\}|<([0-9A-F]{2})>', text[i:])
        if m:
            b = int(m.group(1) or m.group(2), 16)
            out.append(b); i += m.end()
            if b == 0xf5:
                line_px = 0
            continue
        out.append(english.ENGLISH[text[i]])
        line_px += english.widths()[english.ENGLISH[text[i]]]
        i += 1
    return bytes(out)


def line_widths(text: str) -> list[int]:
    """Pixel width of each line of an English string (as the VWF draws it)."""
    w = english.widths()
    res, cur, i = [], 0, 0
    while i < len(text):
        m = re.match(r'\{@(\d+)\}', text[i:])
        if m:
            cur = max(cur, int(m.group(1))); i += m.end(); continue
        m = re.match(r'\{([0-9A-F]{2})\}|<([0-9A-F]{2})>', text[i:])
        if m:
            b = int(m.group(1) or m.group(2), 16)
            if b in (0xf5, 0xfd, 0xff):
                res.append(cur); cur = 0
            i += m.end(); continue
        cur += w[english.ENGLISH[text[i]]]; i += 1
    return res + [cur]


NAME_PX = 40   # a typed name is counted as 40 px, as in Mari-chan


def word_px(word: str) -> int:
    w = english.widths()
    total, i = 0, 0
    while i < len(word):
        if word.startswith('{NAME}', i):
            total += NAME_PX; i += 6
        elif word[i] == '<':
            total += 8; i += 4
        else:
            total += w[english.ENGLISH[word[i]]]; i += 1
    return total


def break_lines(words: list[str], limit: int = english.LINE_PX, rows: int = 3) -> list[str]:
    """Split a box's words into lines of at most `limit` px: even lines, no lone short last word, at most `rows` lines."""
    space = english.widths()[0]
    n = len(words)
    px = [word_px(x) for x in words]

    def width(a, b):
        return sum(px[a:b]) + space * (b - a - 1)

    best = {n: (0, [])}
    for a in range(n - 1, -1, -1):
        cand = None
        for b in range(a + 1, n + 1):
            wd = width(a, b)
            if wd > limit:
                break
            if b == n:
                pen = 400 if (b - a == 1 and a > 0 and wd < 40) else 0
                pen += 0
            else:
                pen = (limit - wd) ** 2 // 10
            if b not in best:
                continue
            cost = pen + 60 + best[b][0]
            if cand is None or cost < cand[0]:
                cand = (cost, [(a, b)] + best[b][1])
        if cand:
            best[a] = cand
    if 0 not in best or len(best[0][1]) > rows:
        raise ValueError(f'does not fit in {rows} lines of {limit} px: {" ".join(words)}')
    return [' '.join(words[a:b]) for a, b in best[0][1]]


# Tables shown in a window narrower than the dialogue box (cells of 8 px, read from WRAM c54a on screen).
# Strings shown in a window narrower than the dialogue box (cells of 8 px, read from WRAM c54a on screen).
NEWS_TABLE, NEWS_PX = '49:5e27', 112
SHOP_TABLE, SHOP_PX = '49:5363', 88           # item names in shop lists, one row
ITEM_TEXT, ITEM_PX = (0x4201, 0x51d1), 64      # outfit and item descriptions, bank 16


def layout(text: str, limit: int = english.LINE_PX, rows: int = 3) -> str:
    """Plain English with `||` between boxes -> dump notation: wrapped rows, `{F5}{FE}` and `{FD}{FE}`."""
    boxes = []
    for box in text.split('||'):
        boxes.append('{F5}{FE}'.join(break_lines(box.split(), limit, rows)))
    return '{FD}{FE}'.join(boxes)


# Mail ends with the sender's name on a fourth row, padded to the right with ideographic spaces.
SIGNATURE = re.compile(r'\{F5\}\{FE\}\u3000{4,}([^\u3000{}]+)(\{[0-9A-F]{2}\})*$')
SENDERS = {'ユウタ': 'Yuta', 'あおやぎ': 'Aoyagi', 'しゅんすけ': 'Shunsuke', 'みつひこ': 'Mitsuhiko', 'ギンジ': 'Ginji',
           'かおる': 'Kaoru', 'みゆき': 'Miyuki', 'しゅり': 'Shuri', 'れいか': 'Reika'}
MAIL_PX = 112


def signed(text: str, sender: str) -> str:
    """Body in up to three rows, then the sender's name against the right edge."""
    rows = break_lines(text.split(), MAIL_PX) if '|' not in text else text.split('|')
    if len(rows) > 3:
        raise ValueError(f'mail body does not fit above the signature: {text}')
    width = sum(english.widths()[english.ENGLISH[c]] for c in sender)
    rows += [' '] * (3 - len(rows)) + [f'{{@{MAIL_PX - width}}}{sender}']
    return '{F5}{FE}'.join(rows)


def load_script(dump=None) -> dict[str, str]:
    """-> {key: text in dump notation}: `|` expanded and the Japanese string's closing codes appended."""
    dump = dump or json.loads(DUMP.read_text())
    limits = {f"{dump['tables'][NEWS_TABLE]['bank']}:{p}": NEWS_PX for p in dump['tables'][NEWS_TABLE]['pointers']}
    limits.update({k: ITEM_PX for k in dump['strings']
                   if k.startswith('16:') and ITEM_TEXT[0] <= int(k[3:], 16) <= ITEM_TEXT[1]})
    names = {f"{dump['tables'][SHOP_TABLE]['bank']}:{p}" for p in dump['tables'][SHOP_TABLE]['pointers']}
    out, long = {}, []
    for ln in SCRIPT.read_text(encoding='utf8').splitlines():
        if not ln.strip() or ln.startswith('#'):
            continue
        key, text = ln.split('\t', 1)
        tail = re.search(r'(\{[0-9A-F]{2}\})*$', dump['strings'][key]['text']).group()
        tail = re.sub(r'^(\{F[AB]\})+', '', tail)   # a name code ending the Japanese is text, not a closing code: the English prints its own
        if key in names and '|' not in text and line_widths(text)[0] > SHOP_PX:
            long.append(f'{key}: item name wider than {SHOP_PX} px: {text}')
            continue
        text = text.rstrip('|')   # the Japanese closing codes already end the last box
        sig = SIGNATURE.search(dump['strings'][key]['text']) if key.startswith('48:') else None
        sig = sig if sig and sig[1] in SENDERS else None
        manual = '{@' in text or '|' in text.replace('||', '')
        if sig:
            try:
                body = signed(text, SENDERS[sig[1]])
            except ValueError as e:
                long.append(f'{key}: {e}')
                continue
        elif not manual:
            try:
                body = layout(text, limits.get(key, english.LINE_PX), 4 if limits.get(key) == ITEM_PX else 3)
            except ValueError as e:
                long.append(f'{key}: {e}')
                continue
        else:   # the engine ignores a line break on an empty line, so a blank row holds a space
            fits = max(3, dump['strings'][key]['text'].split('{FD}')[0].count('{F5}{FE}') + 1)
            if max(len(box.split('|')) for box in text.split('||')) > fits:
                long.append(f'{key}: more than {fits} lines in one box: {text}')
                continue
            body = '{F5}{FE}'.join(line or ' ' for line in text.split('|'))
        out[key] = body.replace('{NAME}', '{FB}') + tail
    if long:
        raise ValueError(f'{len(long)} strings too long:\n' + '\n'.join(long))
    return out


def apply(rom: bytearray, dump=None, script=None) -> dict:
    dump = dump or json.loads(DUMP.read_text())
    script = script if script is not None else load_script(dump)
    tables, strings = dump['tables'], dump['strings']
    todo = [k for k, t in tables.items()
            if any(f"{t['bank']}:{p}" in script for p in t['pointers'] if p != '0000')]
    # first-fit decreasing: biggest tables first, each into the first free bank with room
    free = {b: 1 for b in FREE_BANKS}
    placed = {}
    encoded = {}
    for tkey in todo:
        t = tables[tkey]
        words = t['pointers']
        enc, order = {}, []
        for p in words:
            if p == '0000':
                continue
            k = f"{t['bank']}:{p}"
            if k not in enc:
                enc[k] = encode(script[k]) if k in script else bytes.fromhex(strings[k]['raw'])
                order.append(k)
        size = 2 * len(words) + sum(len(enc[k]) for k in order)
        if size > 0x4000:
            raise SystemExit(f'table {tkey} needs {size} bytes: more than a bank')
        encoded[tkey] = (enc, order, size)
    for tkey in sorted(todo, key=lambda k: -encoded[k][2]):
        t = tables[tkey]
        words = t['pointers']
        enc, order, size = encoded[tkey]
        bank = next((b for b in free if free[b] + size <= 0x4000), None)
        if bank is None:
            raise SystemExit(f'out of free text space placing table {tkey} ({size} bytes)')
        used = free[bank]
        base = BANK + used
        at, addr = base + 2 * len(words), {}
        for k in order:
            addr[k] = at; at += len(enc[k])
        off = fileoff(bank, base)
        for i, p in enumerate(words):
            if p == '0000':
                w = 0
            else:
                w = addr[f"{t['bank']}:{p}"]
            rom[off + 2 * i:off + 2 * i + 2] = w.to_bytes(2, 'little')
        for k in order:
            o = fileoff(bank, addr[k]); rom[o:o + len(enc[k])] = enc[k]
        placed[tkey] = (bank, base)
        free[bank] = used + size
    for slot, tkey in dump['index'].items():
        if tkey in placed:
            g, k = map(int, slot.split(':'))
            entry = (rom[GROUP_TABLE + 2 * g] | rom[GROUP_TABLE + 2 * g + 1] << 8) + 3 * k
            bank, base = placed[tkey]
            rom[entry:entry + 3] = bytes((base & 0xff, base >> 8, bank))
    return {'tables': len(placed), 'strings': len(script)}


def fix_checksum(rom: bytearray) -> None:
    rom[0x14e] = rom[0x14f] = 0
    s = sum(rom) & 0xffff
    rom[0x14e], rom[0x14f] = s >> 8, s & 0xff
