"""Find every LZ block the code names directly: each call of the two unpackers, 0x0ac9 (screen off) and 0x0b7e (waits for
the screen between bytes), with fixed parameters.

Both take C = ROM bank, DE = source in that bank, HL = destination. A site is "fixed" when the loads sit
within the 16 bytes before the call: `21 lo hi` (HL), `11 lo hi` (DE), `0e bb` (C). The rest (registers from tables or
RAM) are returned as dynamic sites.
"""
import re

from lz import decompress

CALLS = re.compile(b'\xcd(?:\xc9\x0a|\x7e\x0b)')


def file_off(bank, addr):
    return bank * 0x4000 + (addr - 0x4000 if bank else addr)


def sites(rom):
    """-> (fixed, dynamic): fixed = [(site_offset, bank, src, dest, de_imm_offset, c_imm_offset)], dynamic = [site_offset]."""
    fixed, dynamic = [], []
    for m in CALLS.finditer(rom):
        s = m.start()
        w = rom[s - 14:s]
        hl = [(i, w[i + 1] | w[i + 2] << 8) for i in range(len(w) - 2) if w[i] == 0x21]
        de = [(i, w[i + 1] | w[i + 2] << 8) for i in range(len(w) - 2) if w[i] == 0x11]
        c = [(i, w[i + 1]) for i in range(len(w) - 1) if w[i] == 0x0e]
        if hl and de and c:
            fixed.append((s, c[-1][1], de[-1][1], hl[-1][1], s - 14 + de[-1][0] + 1, s - 14 + c[-1][0] + 1))
        else:
            dynamic.append(s)
    return fixed, dynamic


def blocks(rom):
    """Decode every fixed site; -> list of dicts (site, bank, src, dest, size, end, data) for the ones that decode."""
    fixed, dynamic = sites(rom)
    out, bad = [], []
    for s, bank, src, dest, de_at, c_at in fixed:
        if not (1 <= bank < len(rom) // 0x4000 and 0x4000 <= src < 0x8000 and 0x8000 <= dest < 0xe000):
            bad.append((s, bank, src, dest)); continue
        try:
            pos = file_off(bank, src)
            data, end = decompress(rom, pos)
        except (IndexError, ValueError):
            bad.append((s, bank, src, dest)); continue
        out.append(dict(site=s, de_at=de_at, c_at=c_at, bank=bank, src=src, dest=dest, size=len(data), end=end - pos + src, data=data))
    return out, bad, dynamic
