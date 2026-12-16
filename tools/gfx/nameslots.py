"""Proportional typed name on the name-entry screen (applied by redraw.apply).

The typed letters sit in five 8x8 tiles at 0x9400 (one per slot). Both places that copy a glyph into a slot (bank 0x28 at 0x42e0 and
0x4342) now call DRAWP, which rebuilds the whole strip: it lays the letters in c56e[0..slot-1] and the new glyph left to right by
their advance widths (table WT, from english.widths()) into a 40-byte scratch frame on the stack, then writes the five tiles.
Glyphs come from the menu font copy at d000 (WRAM bank 2), which nameentry.apply fills with left-aligned glyphs. Deleting draws the
blank glyph 0xef at the last letter's slot, which erases it (the strip is rebuilt from the earlier letters only).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'text')]
import english  # noqa: E402

BANK_OFF = 0x28 * 0x4000 - 0x4000            # file offset = BANK_OFF + cpu address
DRAWP = 0x7b51                               # free tail of bank 0x28
SITES = (0x42e0, 0x4342)                     # `ld b,16 / ld a,2 / ldh (70),a / call 09c1 / ld a,(hl+) / ld (de),a / inc de / dec b / jr nz`
OLD_COPY = bytes.fromhex('06103e02e070cdc1092a12130520f7')


class Asm:
    def __init__(self, base):
        self.base, self.b, self.labels, self.fix = base, bytearray(), {}, []

    def emit(self, *bs):
        for x in bs:
            self.b += bytes(x) if isinstance(x, (bytes, bytearray)) else bytes([x])

    def label(self, name):
        self.labels[name] = len(self.b)

    def jr(self, op, name):
        self.emit(op, 0)
        self.fix.append((len(self.b) - 1, name))

    def word(self, name):
        self.emit(0, 0)
        self.fix.append((len(self.b) - 2, name + ':w'))

    def done(self, ext):
        for at, name in self.fix:
            if name.endswith(':w'):
                t = ext.get(name[:-2], self.labels.get(name[:-2]))
                if name[:-2] in self.labels:
                    t = self.base + self.labels[name[:-2]]
                self.b[at:at + 2] = t.to_bytes(2, 'little')
            else:
                d = self.labels[name] - (at + 1)
                assert -128 <= d <= 127, (name, d)
                self.b[at] = d & 0xff
        return bytes(self.b)


def width_table() -> bytes:
    w = english.widths()
    return bytes(min(w[c], 9) if c < 0xf0 else 0 for c in range(0xf0))


def build() -> bytes:
    a = Asm(DRAWP)
    e = a.emit
    adv_hl_if_carry = (0x30, 0x01, 0x24)        # jr nc,+1 ; inc h
    e(0xf5, 0xc5, 0xd5, 0xe5)                   # push af,bc,de,hl
    e(0xfa, 0xbc, 0xd1, 0x5f)                   # ld a,(d1bc) ; ld e,a
    e(0xe8, 0xd0)                               # add sp,-48
    e(0xf8, 0x2a, 0x73)                         # ld hl,sp+42 ; ld (hl),e     slot
    e(0xf8, 0x00, 0x06, 0x2a, 0xaf)             # ld hl,sp+0 ; ld b,42 ; xor a
    a.label('clr'); e(0x22, 0x05); a.jr(0x20, 'clr')
    e(0x3e, 0x02, 0xe0, 0x70)                   # SVBK = 2
    a.label('loop')
    e(0xf8, 0x29, 0x7e, 0x57)                   # i -> d
    e(0xf8, 0x2a, 0x7e, 0xba); a.jr(0x28, 'last')
    e(0x21, 0x6e, 0xc5, 0x7d, 0x82, 0x6f, 0x7e, 0x4f)      # c = c56e[i]
    e(0x21); a.word('WT'); e(0x7d, 0x81, 0x6f, *adv_hl_if_carry, 0x7e, 0x47)   # b = WT[c]
    e(0x26, 0x00, 0x69, 0x29, 0x29, 0x29, 0x29, 0x11, 0x00, 0xd0, 0x19, 0x54, 0x5d)   # de = d000 + c*16
    e(0xf8, 0x2b, 0x70)                         # ld hl,sp+43 ; ld (hl),b
    e(0xcd); a.word('render')
    e(0xf8, 0x2b, 0x46)                         # ld b,(hl)
    e(0xf8, 0x28, 0x7e, 0x80, 0x77)             # X += b
    e(0xf8, 0x29, 0x34)                         # i++
    a.jr(0x18, 'loop')
    a.label('last')
    e(0xf8, 0x30, 0x2a, 0x5f, 0x56)             # de = new glyph pointer
    e(0xcd); a.word('render')
    e(0x11, 0x00, 0x94, 0x0e, 0x00)             # de = 9400 ; c = 0
    a.label('tile')
    e(0xf8, 0x00, 0x7d, 0x81, 0x6f, *adv_hl_if_carry, 0x06, 0x08)
    a.label('row')
    for _ in range(2):
        e(0xcd, 0xc1, 0x09, 0x7e, 0x12, 0x13)   # wait ; ld a,(hl) ; ld (de),a ; inc de
    e(0x7d, 0xc6, 0x05, 0x6f, *adv_hl_if_carry)
    e(0x05); a.jr(0x20, 'row')
    e(0x0c, 0x79, 0xfe, 0x05); a.jr(0x20, 'tile')
    e(0xaf, 0xe0, 0x70, 0xe8, 0x30, 0xe1, 0xd1, 0xc1, 0xf1, 0xc9)
    a.label('render')                           # de = glyph; frame base sp+2
    e(0xf8, 0x2a, 0x7e, 0x4f, 0xe6, 0x07, 0x47)             # c = X ; b = X & 7
    e(0x79, 0xcb, 0x3f, 0xcb, 0x3f, 0xcb, 0x3f, 0x4f)       # c = X >> 3
    e(0xf8, 0x02, 0x7d, 0x81, 0x6f, *adv_hl_if_carry)       # hl = scratch + k
    for r in range(8):
        e(0x1a, 0x13, 0x13, 0xd5, 0x57, 0x1e, 0x00, 0xc5, 0x48, 0x0c, 0x0d)
        a.jr(0x28, f'ns{r}')
        a.label(f'sh{r}'); e(0xcb, 0x3a, 0xcb, 0x1b, 0x0d); a.jr(0x20, f'sh{r}')
        a.label(f'ns{r}')
        e(0xc1, 0x7e, 0xb2, 0x22, 0x7e, 0xb3, 0x77, 0x7d, 0xc6, 0x04, 0x6f, *adv_hl_if_carry, 0xd1)
    e(0xc9)
    a.label('WT')
    e(width_table())
    return a.done({})


def apply(rom: bytearray) -> None:
    code = build()
    at = BANK_OFF + DRAWP
    assert all(b == 0xff for b in rom[at:at + len(code)]), 'DRAWP space not free'
    assert DRAWP + len(code) <= 0x8000, len(code)
    rom[at:at + len(code)] = code
    for s in SITES:
        o = BANK_OFF + s
        assert bytes(rom[o:o + 15]) == OLD_COPY, bytes(rom[o:o + 15]).hex()
        rom[o:o + 15] = bytes([0xcd, DRAWP & 0xff, DRAWP >> 8]) + bytes(12)
