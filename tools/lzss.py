"""Virus (Saturn) LZSS, as implemented in 1ST_READ.PRG at 0x06033F56.

Stream: flag bytes, LSB first; bit 1 = literal byte, bit 0 = match of 2 bytes b1 b2:
length = (b1 >> 4) + 2, source = ((b1 & 15) << 8) | b2, an ABSOLUTE position in a 4096-byte ring.
The ring write position starts at 0; every output byte is also written to the ring.
"""


def decompress(src, pos, out_len):
    ring = bytearray(4096)
    w = 0
    out = bytearray()
    flags = 0
    bits = 0
    while len(out) < out_len:
        if bits == 0:
            flags = src[pos]; pos += 1; bits = 8
        bit = flags & 1; flags >>= 1; bits -= 1
        if bit:
            b = src[pos]; pos += 1
            out.append(b); ring[w] = b; w = (w + 1) & 0xFFF
        else:
            b1, b2 = src[pos], src[pos + 1]; pos += 2
            n = (b1 >> 4) + 2
            r = ((b1 & 15) << 8) | b2
            for _ in range(n):
                b = ring[r]; r = (r + 1) & 0xFFF
                out.append(b); ring[w] = b; w = (w + 1) & 0xFFF
    return bytes(out[:out_len]), pos


def compress(data):
    """Greedy LZSS encoder compatible with decompress() (matches against the ring's absolute positions)."""
    out = bytearray()
    ring = bytearray(4096)
    w = 0
    i = 0
    n = len(data)
    while i < n:
        flag_pos = len(out); out.append(0); flags = 0
        for bit in range(8):
            if i >= n:
                break
            best_len, best_src = 0, 0
            maxlen = min(17, n - i)
            if maxlen >= 2:
                # search previously written ring bytes (last 4096 output bytes, excluding not-yet-written)
                written = min(i, 4096 - maxlen)
                for back in range(1, written + 1):
                    src = (w - back) & 0xFFF
                    k = 0
                    while k < maxlen:
                        # bytes produced during the match itself overlap into the ring as they are written
                        c = data[i - back + k] if back > k else data[i - back + (k % back)]
                        if c != data[i + k]:
                            break
                        k += 1
                    if k > best_len:
                        best_len, best_src = k, src
                        if k == maxlen:
                            break
            if best_len >= 3:
                b1 = ((best_len - 2) << 4) | (best_src >> 8)
                out += bytes([b1, best_src & 0xFF])
                for _ in range(best_len):
                    ring[w] = data[i]; w = (w + 1) & 0xFFF; i += 1
            else:
                flags |= 1 << bit
                out.append(data[i]); ring[w] = data[i]; w = (w + 1) & 0xFFF; i += 1
        out[flag_pos] = flags
    return bytes(out)
