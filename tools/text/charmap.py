"""Glyph code -> character for the dialogue font (the game's own text format).

The font is bank 0x40 (64), 16 bytes per glyph from CPU 0x4001 (1bpp doubled into both bit planes), indexed by the byte
in the string. Codes 0x00-0xec are glyphs; 0xf0-0xff are controls. Glyphs that are UI marks or not yet identified are
None here and appear as `<XX>` in the dump (exact, reversible).
"""

ROWS = [
    "　0123456789ABCDE",    # 0x00-0x0f: 0x00 is the ideographic space
    "FGHIJKLMNOPQRSTU",    # 0x10
    "VWXYZあいうえおかきくけこさ",    # 0x20
    "しすせそたちつてとなにぬねのはひ",    # 0x30
    "ふへほまみむめもやゆよらりるれろ",    # 0x40
    "わをんがぎぐげござじずぜぞだぢづ",    # 0x50
    "でどばびぶべぼぱぴぷぺぽぁぃぅぇ",    # 0x60
    "ぉゃゅょっアイウエオカキクケコサ",    # 0x70
    "シスセソタチツテトナニヌネノハヒ",    # 0x80
    "フヘホマミムメモヤユヨラリルレロ",    # 0x90
    "ワヲンガギグゲゴザジズゼゾダヂヅ",    # 0xa0
    "デドバビブベボパピプペポァィゥェ",    # 0xb0
    "ォャュョッ。、？！「」…・〜ー（",    # 0xc0
    "）／♥★♪\0人次今友月火水木金土",    # 0xd0: 0xd5 unidentified
    "日色作成\0\0@\0\0\0\0\0\0",    # 0xe0: 0xe4 0xe5 0xe7 0xe8 0xe9-0xec UI marks / unidentified
]
CHARS = [None if c == "\0" else c for c in "".join(ROWS)]
CHARS += [None] * (0xed - len(CHARS))
assert len(CHARS) == 0xed, len(CHARS)
ENC = {c: i for i, c in enumerate(CHARS) if c is not None}
assert len(ENC) == len([c for c in CHARS if c is not None]), "duplicate glyph in charmap"
