"""The game's LZ decompressor (bank 0 0x0ac9; C = bank, DE = source, HL = destination), ported to Python.

Source layout: u16 little-endian output size, one escape byte, then the stream. Any byte but the escape is a literal.
The escape byte is followed by b9, b8: length = (b8 & 15) + 4, and when that is 0x13 one more byte is added to 0x13;
position = (b8 >> 4) << 8 | b9, an offset from the start of the output (a 4096-byte ring): positions at or past the
output size mean 0x1000 less, and one before the start reads a zero.
"""


def decompress(rom: bytes, pos: int):
    """-> (data, end): the output and the file offset just past the stream; IndexError/ValueError if malformed."""
    size = rom[pos] | rom[pos + 1] << 8
    esc = rom[pos + 2]
    p, out = pos + 3, bytearray()
    while len(out) < size:
        a = rom[p]; p += 1
        if a != esc:
            out.append(a)
            continue
        b9, b8 = rom[p], rom[p + 1]; p += 2
        n = (b8 & 15) + 4
        if n == 0x13:
            n += rom[p]; p += 1
        q = (b8 >> 4) << 8 | b9
        if q >= size:
            q -= 0x1000
        for _ in range(n):
            if len(out) >= size:
                break
            out.append(out[q] if 0 <= q < len(out) else 0)
            q += 1
    return bytes(out[:size]), p


def compress(data: bytes) -> bytes:
    """A stream the game's decoder reads back to `data`: u16 size, an escape byte nothing else uses, then literals and
    escape + position + length tokens (copies of 4-0x12+255 bytes from a 4096 ring, see decompress). Greedy longest match."""
    n = len(data)
    used = set(data)
    esc = next((b for b in range(256) if b not in used), None)
    if esc is None:
        esc = min(range(256), key=data.count)
    out = bytearray((n & 0xff, n >> 8, esc))
    i = 0
    while i < n:
        # longest match, lowest position on a tie: each find only looks for something longer than the best so far
        best, pos = 0, 0
        limit, stop = min(n - i, 255), min(i, 0x1000)
        q = data.find(data[i:i + 4], 0, stop + 3) if limit >= 4 else -1
        while 0 <= q < stop:
            k = max(best + 1, 4)
            while k < limit and data[q + k] == data[i + k]:
                k += 1
            best, pos = k, q
            if best >= limit:
                break
            q = data.find(data[i:i + best + 1], q + 1, stop + best)
        # a token costs 3 bytes (4 when long); only worth it from 4 bytes on, and the escape byte must stay unique
        if best >= 4:
            ln = best
            if ln >= 0x13:
                out += bytes((esc, pos & 0xff, (pos >> 8) << 4 | 15, ln - 0x13))
            else:
                out += bytes((esc, pos & 0xff, (pos >> 8) << 4 | (ln - 4)))
            i += ln
        else:
            if data[i] == esc:  # only when the escape is not free: encode the byte as a 4-byte copy is impossible, so refuse
                raise ValueError('no free escape byte')
            out.append(data[i])
            i += 1
    assert decompress(bytes(out), 0)[0] == data
    return bytes(out)
