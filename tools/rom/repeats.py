"""Optional (`build.py --qol no-repeats`): strangers in the street stop wasting her weekend.

In the original each of the 58 stranger scenes (0x3c5-0x3fe, cafe tips and remarks on her outfit) comes back every weekend, because the
way to the next day clears their "seen" flags; and seven of them stop her, look at her outfit and say she looked like someone else.
Here a scene plays once a game, and one of those seven starts only when her outfit gets a remark, so the remark is still there to be found.
(0x3c5 and 0x3c7 judge her too, but have something to say when the outfit does not match: they only play once.)
"""
CLEAR = 3 * 0x4000 + 0x1cd0         # 03:5cd0: ld de,c990 / ld hl,03c5 / add hl,de / ld a,0 / 58 x ld (hl+),a
START = 8 * 0x4000 + 0x3bbc         # 08:7bbc: every street scene starts here, its number in cea6/cea7
CODE = 0x7c90                       # bank 8, free
JUDGES = {0xc8: 0x0b, 0xd9: 0x0a, 0xdb: 0x0c, 0xdc: 0x0b, 0xed: 0x0a, 0xef: 0x0c, 0xf0: 0x0b}   # scene: kind of person


def apply(rom: bytearray) -> None:
    clear = bytes.fromhex('1190c921c503193e00') + b'\x22' * 58
    assert bytes(rom[CLEAR:CLEAR + len(clear)]) == clear, 'unexpected code where the seen flags are cleared'
    rom[CLEAR:CLEAR + 2] = bytes((0x18, len(clear) - 2))                    # jr over it

    out, labels, jumps = bytearray(), {}, []

    def emit(code: str):
        out.extend(bytes.fromhex(code))

    def jr(op: int, name: str):
        out.extend((op, 0))
        jumps.append((len(out) - 1, name))

    emit('faa7ce fe03'); jr(0x20, 'go')                                     # not a 0x3xx scene
    emit('faa6ce 4f 21 0000'); table = len(out) - 2                         # ld c,scene; ld hl,table
    labels['next'] = len(out)
    emit('2a feff'); jr(0x28, 'go')                                         # not one of the seven
    emit('b9 2a'); jr(0x20, 'next')                                         # cp c; ld a,(hl+): the kind
    emit('eabbce')                                                          # as command 51 does for its checks
    for check, answer in (('b04c', '02d0'), ('6653', '03d0')):              # 06:4cb0 and 06:5366 through the far call 06c0
        emit(f'21{check} 3e06 cdc006 fa{answer} fe01'); jr(0x28, 'go')
    emit('c36668')                                                          # no remark: go on looking, as when the place is wrong
    labels['go'] = len(out)
    emit('fa26c9 c3bf7b')                                                   # the instruction the hook replaced
    out[table:table + 2] = (CODE + len(out)).to_bytes(2, 'little')
    for scene, kind in JUDGES.items():
        out.extend((scene, kind))
    out.append(0xff)
    for at, name in jumps:
        out[at] = labels[name] - (at + 1) & 0xff
    at = 8 * 0x4000 + CODE - 0x4000
    assert all(b == 0xff for b in rom[at:at + len(out)]), 'bank 8 space is not free'
    assert bytes(rom[START:START + 3]) == bytes.fromhex('fa26c9'), 'unexpected code where street scenes start'
    rom[at:at + len(out)] = out
    rom[START:START + 3] = bytes((0xc3, CODE & 0xff, CODE >> 8))
