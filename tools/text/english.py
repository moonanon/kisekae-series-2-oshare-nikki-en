"""English glyph codes, font patch and widths for the dialogue font (bank 64 `0x4001`, 16 bytes a glyph).

Digits and A-Z are the game's own codes (0x01-0x24: '0' is 0x01). Lowercase letters and the odd punctuation are drawn over
hiragana codes (so leftover Japanese kana in a mixed build reads as garbage); ASCII look-alikes replace the game's marks
(？！。、…／（）♥). The space is the ideographic space 0x00, 3 px wide.
"""
from functools import lru_cache

import font

FONT_ROM = 0x100001            # bank 64 CPU 0x4001
ENGLISH = {**{str(i): 1 + i for i in range(10)}, **{chr(65 + i): 0x0b + i for i in range(26)},
           **{chr(97 + i): 0x25 + i for i in range(26)},
           "'": 0x3f, '-': 0x40, '"': 0x41, ':': 0x42, ';': 0x43, '%': 0x44, '+': 0x45, '&': 0x46,
           '.': 0xc5, ',': 0xc6, '?': 0xc7, '!': 0xc8, '…': 0xcb, '/': 0xd1, '(': 0xcf, ')': 0xd0, '♥': 0xd2, ' ': 0x00}
SPACE_PX = 3


@lru_cache(maxsize=None)
def widths() -> list[int]:
    w = [8] * 256
    for ch, code in ENGLISH.items():
        w[code] = SPACE_PX if ch == ' ' else font.metrics(ch)[1] if ch in font.FONT else 8
    return w


def patch_font(rom: bytearray) -> None:
    """Draw each English glyph at its code, pushed to the left edge (the VWF shifts it right as needed)."""
    for ch in font.FONT:
        left, _ = font.metrics(ch)
        at = FONT_ROM + 16 * ENGLISH[ch]
        rom[at:at + 16] = b''.join(bytes(((r << left) & 0xff,) * 2) for r in font.rows(ch))
    at = FONT_ROM
    rom[at:at + 16] = bytes(16)   # code 0 stays blank


def encode(text: str) -> bytes:
    """Test encoder: '|' = line break (F5 FE), '||' = box end (FD FE), end of string FE FF."""
    for line in text.replace('||', '|').split('|'):
        assert px(line) <= LINE_PX, (px(line), line)
    out = bytearray()
    i = 0
    while i < len(text):
        if text.startswith('||', i):
            out += bytes((0xfd, 0xfe)); i += 2
        elif text[i] == '|':
            out += bytes((0xf5, 0xfe)); i += 1
        else:
            out.append(ENGLISH[text[i]]); i += 1
    return bytes(out + bytes((0xfe, 0xff)))


LINE_PX = 119          # 15 tiles of 8 px; a full 120 px line wraps the engine's cell counter (see vwf.py)
ORPHAN_PX = 40         # a word narrower than this does not stand alone on a row


def px(text: str) -> int:
    """Width in px of one line of English as the VWF draws it (every glyph's advance, ink + 1 px gap)."""
    w = widths()
    return sum(w[ENGLISH[c]] for c in text)


def wrap(text: str, limit: int = LINE_PX) -> list[str]:
    """Greedy word wrap to the window width (the real balancer/orphan rules come later)."""
    lines, cur = [], ''
    for word in text.split():
        trial = f'{cur} {word}' if cur else word
        if cur and px(trial) > limit:
            lines.append(cur); cur = word
        else:
            cur = trial
    return lines + [cur]
