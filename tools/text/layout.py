"""Which window every string is drawn in, and whether its English fits there.

The limits are the game's own. Every text window is a 9-byte record in bank 1 at 0x5dab: map address, tile address, map
rows, bytes of tiles, map rows per line, attribute. Text is shown by one routine, `call 0x0f58`, with B = group<<4|table,
C = string index and E = window number, so many strings' windows can be read from the calls. Dialogue is shown by the
scene scripts (banks 9-15), whose text command names the string and the window: see scenes(). Strings picked at run time
come from RANGES (read from the code by hand) and from src/text/windows-seen.json (tools/emu/playall.py). A string no
source places is measured against the narrowest dialogue window, never the widest.

    python3 -I tools/text/layout.py            # check src/text/script-en.tsv, list every fault and the unknown windows
"""
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEEN = ROOT / 'src' / 'text' / 'windows-seen.json'
RECORDS, COUNT = 0x5dab, 38
SHOW = b'\xcd\x58\x0f'                       # call 0x0f58
# Strings whose index is worked out at run time: (B, first index, last index, window). From the code before each call.
RANGES = [
    (0xe0, 0x0d, 0x10, 18), (0xe0, 0x11, 0x15, 19),              # season, time of day (redraw.py widens both)
    (0xe0, 0x2e, 0x51, 0), (0xe0, 0x90, 0x9b, 0), (0xe0, 0x76, 0x7b, 2),
    (0xe4, 0x23, 0x26, 2), (0xe4, 0x24, 0x26, 0),
    (0xa0, 0x18, 0x3d, 30), (0xa0, 0x18, 0x3d, 32), (0xa0, 0x3f, 0x4f, 36), (0xa0, 0x9e, 0x9e, 36), (0xa0, 0x83, 0x8f, 36),
    (0x00, 0x00, 0x2f, 21), (0x00, 0x70, 0xff, 21), (0x00, 0x30, 0x6f, 29),   # accessories, makeup | outfits
    (0x70, 0x21, 0x34, 0), (0xa1, 0x00, 0x08, 0), (0xa0, 0x90, 0x91, 0),      # go into a shop, today's date, holidays start
    (0xa0, 0x73, 0x7b, 31), (0xe1, 0, 255, 33), (0xe7, 0, 255, 2),            # friends' profiles, item received, pattern ideas
    (0xe1, 0, 0x65, 10), (0xe0, 0, 0x0b, 10), (0xe0, 0x7f, 0x81, 10),    # name lists beside her picture (23:5dad)
    (0xa2, 0, 255, 22), (0xa2, 0, 255, 37), (0xa3, 0, 255, 28),
    (0xe5, 0, 255, 5), (0xe6, 0, 255, 2),                          # shop lists (windows 5-8), Fashion News
    *[(0xf0 + i, 0, 255, 26) for i in range(11)], (0xfb, 0, 255, 27),  # mail received, mail to send
]
SCENES = (0x24000, 0x40000)                  # banks 9-15: scene scripts, one byte per command and its arguments
TEXT = 2                                     # command `02 B C mode`: show string B:C (handler 03:559c, drawn at 03:4133)
NARROW = 14                                  # cells of window 3, the narrowest dialogue window
SPLIT = {(12, 1): 7}                         # window 20 (empty clothes pattern): cells 7-11 are on the next map row
WIDER = {18: 6, 19: 8, **{w: 10 for w in range(10, 18)}}   # cells after tools/gfx/redraw.py and lists.py move these windows


def windows(rom: bytes) -> list[tuple[int, int]]:
    """-> [(cells, text rows)] by window number."""
    out = []
    for i in range(COUNT):
        r = rom[RECORDS + 9 * i:RECORDS + 9 * i + 9]
        cells, rows = (r[5] | r[6] << 8) // 16, -(-r[4] // r[7])
        out.append((WIDER.get(i, cells), rows))
    return out


def calls(rom: bytes):
    """Every fixed `call 0x0f58`: (B, C or None, window)."""
    for m in re.finditer(re.escape(SHOW), rom[:0x100000]):
        w = rom[m.start() - 12:m.start()]
        if w[-2] != 0x1e:                    # ld e,window
            continue
        window, r = w[-1], w[:-2]
        if r[-2] == 0x16:                    # ld d,n
            r = r[:-2]
        b = c = None
        for _ in range(3):
            if r[-3] == 0x01 and b is None and c is None:
                c, b = r[-2], r[-1]
                break
            if r[-2] == 0x06:
                b, r = r[-1], r[:-2]
            elif r[-2] == 0x0e:
                c, r = r[-1], r[:-2]
            elif r[-1] in (0x47, 0x4f):      # ld b,a / ld c,a: picked at run time
                r = r[:-1]
            else:
                break
        if b is not None:
            yield b, c, window


def scenes(rom: bytes):
    """Every string the scene scripts may show: (B, C, window). Mode 2 is window 3 (14 cells); 0, 1 and 3 are window 0 (15).

    Reads the command's bytes wherever they stand instead of walking the scripts: a script holds jump tables the walk
    loses step in, and a chance match only makes a line be measured in one window more.
    """
    for at in range(*SCENES):
        if rom[at] == TEXT and rom[at + 3] < 4:
            yield rom[at + 1], rom[at + 2], 3 if rom[at + 3] == 2 else 0


def places(rom: bytes, dump: dict) -> dict[str, set[tuple[int, int]]]:
    """-> {string key: {(cells, rows)}} for every string whose window is known."""
    boxes, out = windows(rom), collections.defaultdict(set)

    def add(b, c, window):
        table = dump['index'].get(f'{b >> 4}:{b & 15}')
        words = dump['tables'][table]['pointers'] if table else []
        if c < len(words) and words[c] != '0000':
            out[f"{dump['tables'][table]['bank']}:{words[c]}"].add(boxes[window])

    for b, c, window in calls(rom):
        if c is not None:
            add(b, c, window)
    for b, first, last, window in RANGES:
        for c in range(first, last + 1):
            add(b, c, window)
    for b, c, window in scenes(rom):
        add(b, c, window)
    if SEEN.exists():
        for key, seen in json.loads(SEEN.read_text()).items():
            out[key] |= {tuple(x) for x in seen}
    return out


def simulate(raw: bytes, widths: list[int], name_px: int, cells: int, rows: int) -> list[str]:
    """Walk one encoded string as the engine does; -> what goes wrong in a window of `cells` tiles and `rows` lines."""
    faults, px, row, at = [], 0, 1, 0
    ended = False

    def close_line():
        if px >= 8 * cells:
            faults.append(f'a line is {px} px, the window holds {8 * cells - 1}')

    while at < len(raw):
        b = raw[at]
        at += 1
        if b < 0xf0:
            px += widths[b]
            if row > rows:
                faults.append(f'line {row} in a window of {rows}')
                row = 1
        elif b in (0xf5, 0xf6, 0xfc):
            close_line()
            px, row = 0, row + 1
        elif b == 0xfd:
            close_line()
            px, row = 0, 1
        elif b in (0xfa, 0xfb):
            px += name_px
        elif b == 0xf7:
            at += 1
            px += 8
        elif b == 0xfe:
            continue
        else:                                # f0-f4 f8 f9 ff end the string
            close_line()
            ended = True
            break
    if not ended:
        faults.append('no end code: the game would read on into whatever follows')
    return list(dict.fromkeys(faults))


def orphan_fault(text: str, cells: int) -> list[str]:
    """A box of dialogue whose last row is one short word (or a lone letter): the row above should have shared its words."""
    import english
    import insert
    if cells < NARROW or '{@' in text:        # item cards are too narrow for the rule; choices sit where the hand points
        return []
    faults = []
    for box in re.sub(r'(\{F[DEF]\})+$', '', text).split('{FD}{FE}'):
        rows = [r.strip() for r in box.split('{F5}{FE}')]
        if any(' ' in r for r in rows) and re.fullmatch(r"[A-Za-z.,!?'-]+", rows[-1]) and insert.word_px(rows[-1]) < english.ORPHAN_PX:
            faults.append(f'"{rows[-1]}" alone on the last row')
    return faults


def split_fault(raw: bytes, widths: list[int], cell: int | None) -> list[str]:
    """A one-line window folded over two map rows: the first row must end in blank space at the fold."""
    if cell is None:
        return []
    px, last_blank = 0, True
    for b in raw:
        if b >= 0xf0:
            break
        if b and px < 8 * cell < px + widths[b]:
            return [f'a letter is cut at {8 * cell} px, where the window folds']
        if b and px >= 8 * cell:
            return [] if last_blank else [f'a word runs over the fold at {8 * cell} px']
        last_blank = b == 0
        px += widths[b]
    return []


CHOICES = re.compile(r'(?:^|\})(\u3000{2,})([^\u3000{}]+)(\u3000{2,})([^\u3000{}]+)\u3000*(?:\{[0-9A-F]{2}\})*$')


def choice_fault(japanese: str, english_text: str) -> str:
    """The hand is placed by code for the Japanese columns, so two choices must start at the same pixels."""
    m = CHOICES.search(japanese)
    row = re.split(r'\{F5\}\{FE\}|\{FD\}\{FE\}', re.sub(r'(\{F[DEF]\})+$', '', english_text))[-1]
    got = [int(n) for n in re.findall(r'\{@(\d+)\}', row)]
    if not m or len(got) < 2:
        return ''
    first = 8 * len(m[1])
    want = [first, first + 8 * (len(m[2]) + len(m[3]))]
    return '' if got[-2:] == want else f'choices at {got[-2:]} px, the hand points at {want}'


def tallest(japanese: str) -> int:
    """Rows of the original's longest box."""
    return max(b.count('{F5}') + 1 for b in re.sub(r'(\{F[DEF]\})+$', '', japanese).split('{FD}'))


def check(rom: bytes, dump: dict, script: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """-> ({key: fault}, [keys with no known window]) for the English in `script` (dump notation)."""
    import english
    import insert
    known, widths = places(rom, dump), english.widths()
    problems, unknown = {}, []
    for key, text in script.items():
        raw = insert.encode(text)
        spots = known.get(key)
        if not spots:
            unknown.append(key)
            # still catch a missing end code, a line wider than any dialogue box may hold and a box of too many lines
            spots = {(NARROW, max(3, tallest(dump['strings'][key]['text'])))}
        for cells, rows in sorted(spots):
            faults = simulate(raw, widths, insert.NAME_PX, cells, rows) + split_fault(raw, widths, SPLIT.get((cells, rows))) + orphan_fault(text, cells)
            if faults:
                problems[key] = f'{cells} cells x {rows} lines: ' + '; '.join(faults)
                break
        off = choice_fault(dump['strings'][key]['text'], text)
        if off:
            problems[key] = '; '.join(filter(None, [problems.get(key), off]))
    return problems, unknown


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import insert
    dump = json.loads(insert.DUMP.read_text())
    rom = next((ROOT / 'roms').glob('*.gbc')).read_bytes()
    bad, unknown = check(rom, dump, insert.load_script(dump))
    en = dict(ln.split('\t', 1) for ln in insert.SCRIPT.read_text().splitlines() if '\t' in ln and ln[0] != '#')
    for key, why in bad.items():
        print(f'{key}\t{why}\t{en[key]}')
    print(f'{len(bad)} faults; {len(unknown)} strings in windows not known yet', file=sys.stderr)
