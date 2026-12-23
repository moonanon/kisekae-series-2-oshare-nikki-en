"""Month names ("Apr") in place of the month number on every screen that shows the date (applied by redraw.apply).

The game keeps the month as an index (0 = April ... 10 = February, then back to 0) and five pieces of code turn it into digit
tiles. Each now calls one bank 0 routine that copies the month's two tiles from a table into two tile slots the screen keeps
for it, so a screen needs two tiles instead of twenty-four:

    top bar        01:5755  schedule, location menu and scenes     tiles 0xea-0xeb (sched.MONTH)
    bottom bar     06:6042  schedule: the week being looked at     tiles 0xa9-0xaa (sched.BAR_MONTH)
    save slots     02:7522, 02:763c                                tiles 0xd1-0xd2 and 0xd7-0xd8 (lists.SAVE_MONTHS)
    status screen  25:4676                                         tiles 0x62-0x63 (redraw.STATUS_MONTH)

The bars and the status screen hold the slots in their maps; the two save slots share one map, so their code writes the cells.
"""
import lists
import narrow
import sched

NAMES = ('Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb', 'Mar')
TABLE = 0x3d00                      # bank 0, free: 16 bytes a month (one bit plane of two tiles), page aligned
ROUTINE = TABLE + 16 * len(NAMES)   # A = month index, HL = address of the first tile; keeps BC and DE
WAIT = 0x09c1                       # the game's wait until video memory can be written
CODE = bytes.fromhex(
    'c5d5'                          # push bc / push de
    'cb375f163d0610'                # swap a / ld e,a / ld d,TABLE >> 8 / ld b,16
    '1a1c4f'                        # row: ld a,(de) / inc e / ld c,a
    'cdc1097922cdc1097922'          # twice: call WAIT / ld a,c / ld (hl+),a
    '0520f0'                        # dec b / jr nz,row
    'd1c1c9')                       # pop de / pop bc / ret


def word(v: int) -> bytes:
    return v.to_bytes(2, 'little')


def tile_address(tile: int) -> int:
    """Background tile number -> address (numbers below 0x80 are at 0x9000)."""
    return (0x8000 if tile >= 0x80 else 0x9000) + 16 * tile


def apply(rom: bytearray, status_tile: int) -> None:
    table = b''.join(narrow.strip(2, [(name, 1)])[::2] for name in NAMES)
    new = table + CODE
    if set(rom[TABLE:TABLE + len(new)]) != {0xff}:
        raise SystemExit('months: the space in bank 0 is in use')
    rom[TABLE:TABLE + len(new)] = new

    def hook(bank: int, at: int, end: int, old: str, index: int, tile: int, cell: int = 0) -> None:
        """Replace the digit code at `at` (its first bytes are `old`) and go on at `end`."""
        code = b'\xfa' + word(index) + b'\x21' + word(tile_address(tile)) + b'\xcd' + word(ROUTINE)
        if cell:                    # ld hl,cell, then two times: call WAIT / ld a,tile / ld (hl+),a
            code += b'\x21' + word(cell) + b''.join(b'\xcd' + word(WAIT) + bytes((0x3e, tile + k, 0x22)) for k in (0, 1))
        code += b'\xc3' + word(end)
        o = bank * 0x4000 + at - 0x4000
        if rom[o:o + len(old) // 2] != bytes.fromhex(old) or at + len(code) > end:
            raise SystemExit(f'months: {bank:02x}:{at:04x} is not what it was')
        rom[o:o + len(code)] = code

    hook(0x01, 0x5755, 0x57eb, '212198cdc109fa76c5', 0xc576, sched.MONTH[0])
    hook(0x06, 0x6042, 0x60cb, 'fa12d03c3c3cfe0c', 0xd012, sched.BAR_MONTH[0])
    hook(0x02, 0x7522, 0x75ae, '218198fae7cf3c3c3c', 0xcfe7, 0xd0 + lists.SAVE_MONTHS[0], 0x9881)
    hook(0x02, 0x763c, 0x76c8, '218b98faf2cf3c3c3c', 0xcff2, 0xd0 + lists.SAVE_MONTHS[1], 0x988b)
    hook(0x25, 0x4676, 0x46d9, 'fa76c5fe062826fe07', 0xc576, status_tile)
