"""Variable-width text for the bank 0 text engine (dialogue boxes).

The engine (`0x12a0`) copies one 16-byte font tile per glyph into a WRAM queue (`c420+`) for a VRAM tile at `c544/5`,
then moves `c544/5` on by one tile and counts cells in `c549` (line width `c54a`). The patch jumps from `0x12ee` (HL = the
glyph's font data, bank 64 mapped, the string pointer on the stack) to a routine that ORs the glyph straight into VRAM at
a pixel offset, over the current tile and the next (a tile's first glyph overwrites what an earlier text left there), then advances by the glyph's width. It does the work of `0x12ee-0x1344`
itself (no queue record) and returns through `0x1345`.

Invariant: `c544/5` is the first tile this line has not touched, `c549` its cell index. When the last glyph left a
tile partly filled (`SHIFT` > 0), that tile is `c544 - 0x10`. The shift is only valid while `c544/5` still equals the
address saved in `LAST` after the previous glyph: a line break, a new box or any other jump moves `c544/5`, which
resets the shift to 0 with no hook at those sites.

A line of exactly 15 tiles (120 px) wraps `c549` and makes the next `{F5}` skip a row: wrap to 119 px or less.

WRAM used: `c5b2` shift, `c5b3/4` last address (a gap no code in the ROM touches).
Bank 0 free space used (the 0xff run `0x2743-0x3fff`): routine at `CODE`, width table (256 bytes, page aligned) at `WIDTHS`.
"""

HOOK = 0x12ee          # `ld de,c420` in the glyph path: HL = font data, [sp] = string pointer
BACK = 0x1345          # `pop af; ld (2100),a; xor a; ret`: the tail of the glyph path
CODE = 0x2800
WIDTHS = 0x2900
SHIFT, LAST = 0xc5b2, 0xc5b3
C544, C545, C546, C547, C549, C54A = 0xc544, 0xc545, 0xc546, 0xc547, 0xc549, 0xc54a
ORIG_HOOK = bytes((0x11, 0x20, 0xc4))   # ld de,$c420
# A line that reaches the last tile has already moved c544 on, so `{F5}` leaves it where it is: it has to reset the
# shift itself, or the next line's first glyph is drawn over the end of this one.
NEWLINE, NEWLINE_CODE = 0x1556, 0x2a00
ORIG_NEWLINE = bytes((0xaf, 0xea, 0x49, 0xc5))   # xor a; ld ($c549),a
OPEN, OPENED, OPEN_CODE = 0x0f78, 0x0fb9, 0x2a10   # `jp 0fb9` after the window record is found


def _asm(org: int) -> bytes:
    out, labels, fix = bytearray(), {}, []

    def emit(*b):
        out.extend(b)

    def w(n):
        return (n & 0xff, n >> 8)

    def label(name):
        labels[name] = org + len(out)

    def jr(op, name):
        emit(op, 0); fix.append((len(out) - 1, name))

    def call(name):
        emit(0xcd, 0, 0); fix.append((len(out) - 2, name, 'abs'))

    def wait_vram(name):
        emit(0xf3); label(name); emit(0xf0, 0x41, 0xcb, 0x4f); jr(0x20, name)   # di; ldh a,(STAT); bit 1,a; jr nz

    # width of the glyph: code = ((HL - 1) >> 4) & 0xff
    emit(0xe5, 0x2b)                                       # push hl; dec hl
    emit(0x7d, 0xcb, 0x37, 0xe6, 0x0f, 0x47)               # ld a,l; swap a; and 0f; ld b,a
    emit(0x7c, 0xcb, 0x37, 0xe6, 0xf0, 0xb0)               # ld a,h; swap a; and f0; or b
    emit(0x6f, 0x26, WIDTHS >> 8, 0x4e)                    # ld l,a; ld h,hi(W); ld c,(hl)               (c = width)
    emit(0xe1)                                             # pop hl                                     (font data)
    # shift: valid only while c544/5 == LAST
    emit(0xfa, *w(C544), 0x5f, 0xfa, *w(C545), 0x57)       # ld a,(c544); ld e,a; ld a,(c545); ld d,a   (de = first untouched tile)
    emit(0xfa, *w(LAST), 0xbb); jr(0x20, 'fresh')          # ld a,(LAST); cp e; jr nz
    emit(0xfa, *w(LAST + 1), 0xba); jr(0x20, 'fresh')      # ld a,(LAST+1); cp d; jr nz
    emit(0xfa, *w(SHIFT), 0x47); jr(0x18, 'have')          # ld a,(SHIFT); ld b,a; jr
    label('fresh')
    emit(0x06, 0x00)                                       # ld b,0
    label('have')
    emit(0xc5, 0xe5)                                       # push bc (b = shift, c = width); push hl (font row pointer)
    emit(0x78, 0xa7); jr(0x28, 'newt')                     # ld a,b; and a; jr z,newt
    emit(0x7b, 0xd6, 0x10, 0x5f, 0x7a, 0xde, 0x00, 0x57)   # continuing: de -= 0x10 (the partly filled tile)
    label('newt')
    emit(0x62, 0x6b)                                       # ld h,d; ld l,e                              (hl = tile A in VRAM)
    # c = row counter; bit 4 set when the glyph reaches the next tile (shift + width > 8)
    emit(0x78, 0x81, 0x0e, 8, 0xfe, 9); jr(0x38, 'row')    # ld a,b; add c; ld c,8; cp 9; jr c
    emit(0x0e, 0x18)                                       # ld c,18
    label('row')
    emit(0xd1, 0x1a, 0x13, 0x13, 0xd5)                     # pop de; ld a,(de); inc de; inc de; push de
    emit(0x57, 0x1e, 0x00, 0x78, 0xa7); jr(0x28, 'first')   # ld d,a; ld e,0; ld a,b; and a; jr z
    label('sh')
    emit(0xcb, 0x3a, 0xcb, 0x1b, 0x3d); jr(0x20, 'sh')     # srl d; rr e; dec a; jr nz
    wait_vram('w1')
    emit(0x7e, 0xb2, 0x22, 0x7e, 0xb2, 0x22, 0xfb)         # (hl)|=d twice (both planes), hl+=2; ei
    jr(0x18, 'next')
    label('first')                                         # shift 0: the tile is new to this line, so what it held goes
    wait_vram('w3')
    emit(0x7a, 0x22, 0x22, 0xfb)                           # ld a,d; ld (hl+),a twice; ei
    label('next')
    emit(0xcb, 0x61); jr(0x28, 'skip')                     # bit 4,c; jr z
    emit(0xe5, 0x7d, 0xc6, 14, 0x6f, 0x7c, 0xce, 0, 0x67)  # push hl; hl += 14 (same row, next tile)
    wait_vram('w2')
    emit(0x7b, 0x22, 0x77, 0xfb, 0xe1)                     # ld a,e; ld (hl+),a; ld (hl),a: always a new tile; ei; pop hl
    label('skip')
    emit(0x0d, 0x79, 0xe6, 0x0f); jr(0x20, 'row')          # dec c; ld a,c; and 0f; jr nz
    emit(0xd1, 0xc1)                                       # pop de; pop bc
    # advance: tile A is consumed when the shift was 0; tile B when shift + width > 8
    emit(0x78, 0xa7); jr(0x20, 'cont')                     # ld a,b; and a; jr nz
    call('adv')
    label('cont')
    emit(0x78, 0x81, 0xfe, 9); jr(0x38, 'nover')           # ld a,b; add c; cp 9; jr c
    call('adv')
    label('nover')
    emit(0x78, 0x81, 0xe6, 0x07, 0xea, *w(SHIFT))          # (shift + width) & 7 -> SHIFT
    emit(0xfa, *w(C544), 0xea, *w(LAST), 0xfa, *w(C545), 0xea, *w(LAST + 1))
    emit(0xe1, 0x23, 0x7d, 0xea, *w(C546), 0x7c, 0xea, *w(C547))   # pop hl; inc hl; string pointer back
    emit(0xc3, *w(BACK))                                   # jp 1345
    label('adv')                                           # c544/5 += 0x10; c549 = (c549 + 1) mod c54a
    emit(0xfa, *w(C544), 0xc6, 0x10, 0xea, *w(C544), 0xfa, *w(C545), 0xce, 0, 0xea, *w(C545))
    emit(0xfa, *w(C549), 0x3c, 0x57, 0xfa, *w(C54A), 0xba)           # a = c549 + 1; d = a; cp d with c54a
    jr(0x20, 'adv1'); emit(0x16, 0)                        # jr nz; ld d,0 (b and c hold shift and width)
    label('adv1')
    emit(0x7a, 0xea, *w(C549), 0xc9)
    for f in fix:
        if len(f) == 3:
            at, name, _ = f
            out[at:at + 2] = labels[name].to_bytes(2, 'little')
        else:
            at, name = f
            d = labels[name] - (org + at + 1)
            assert -128 <= d < 128, name
            out[at] = d & 0xff
    return bytes(out)


def patch(rom: bytearray, widths: list[int]) -> None:
    code = _asm(CODE)
    assert CODE + len(code) <= WIDTHS, len(code)
    assert all(b == 0xff for b in rom[CODE:WIDTHS + 256]), 'VWF space in bank 0 is not free'
    rom[CODE:CODE + len(code)] = code
    rom[WIDTHS:WIDTHS + 256] = bytes(widths)
    assert rom[HOOK:HOOK + 3] == ORIG_HOOK, 'unexpected code at the glyph hook'
    rom[HOOK:HOOK + 3] = bytes((0xc3, CODE & 0xff, CODE >> 8))   # jp CODE
    reset = bytes((0xaf, 0xea, SHIFT & 0xff, SHIFT >> 8, 0xea, C549 & 0xff, C549 >> 8, 0xc9))
    assert rom[NEWLINE:NEWLINE + 4] == ORIG_NEWLINE, 'unexpected code at the newline hook'
    assert all(b == 0xff for b in rom[NEWLINE_CODE:NEWLINE_CODE + len(reset)]), 'newline routine space is not free'
    rom[NEWLINE_CODE:NEWLINE_CODE + len(reset)] = reset
    rom[NEWLINE:NEWLINE + 4] = bytes((0xcd, NEWLINE_CODE & 0xff, NEWLINE_CODE >> 8, 0x00))
    # A text that fills its window's last tile leaves c544 on the next window's first one, which looks like a line going on:
    # opening a window (0x0f58) starts at shift 0 as well.
    start = bytes((0xaf, 0xea, SHIFT & 0xff, SHIFT >> 8, 0xc3, *OPENED.to_bytes(2, 'little')))        # xor a; ld (SHIFT),a; jp 0fb9
    assert rom[OPEN:OPEN + 3] == bytes((0xc3, *OPENED.to_bytes(2, 'little'))), 'unexpected code in the window routine'
    assert all(b == 0xff for b in rom[OPEN_CODE:OPEN_CODE + len(start)]), 'window routine space is not free'
    rom[OPEN_CODE:OPEN_CODE + len(start)] = start
    rom[OPEN + 1:OPEN + 3] = OPEN_CODE.to_bytes(2, 'little')
