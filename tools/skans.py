"""Chapter title cards (SKANSnn.BIN): blocks of [u32 stored size][payload]; compressed payloads start with
[u8 method][u24 unpacked size].

Method 0x0100 = LZSS (tools/lzss.py). The letter-sprite block unpacks to:
  u16 count, then per glyph: u16 type (0x0400 = 8bpp), u16 width, u16 height, width*height pixel bytes.
The typewriter script near the end of the file holds frames of (glyph, size word, x, y) entries,
where size word = (width/8) << 8 | height and y is relative to the 30-px letterbox.
"""
import struct
import lzss


def find_glyph_block(d):
    for p in range(0, len(d) - 8):
        c, mu = struct.unpack('>II', d[p:p + 8])      # u32 stored size, then u8 method + u24 unpacked size
        m, u = mu >> 24, mu & 0xFFFFFF
        if m != 1 or not (64 < u < 0x40000) or not (16 < c < 0x40000) or p + 4 + c > len(d):
            continue
        try:
            out, end = lzss.decompress(d, p + 8, u)
        except IndexError:
            continue
        n = struct.unpack('>H', out[:2])[0]
        if not 1 <= n <= 40:
            continue
        pos, glyphs = 2, []
        try:
            for _ in range(n):
                t, w, h = struct.unpack('>HHH', out[pos:pos + 6])
                if t & 0xFF00 != 0x0400 or w % 8 or not (0 < w <= 512 and 0 < h <= 256):
                    raise ValueError
                glyphs.append((w, h, out[pos + 6:pos + 6 + w * h]))
                pos += 6 + w * h
        except (ValueError, struct.error):
            continue
        if pos == len(out):
            return p, glyphs
    return None, None


def find_script(d):
    """Locate the typewriter frames: the run of frames 'count, count*(g,size,x,y)' with count 1,2,3..."""
    for p in range(0, len(d) - 14, 2):
        if struct.unpack('>HH', d[p:p + 4]) == (1, 0) and struct.unpack('>HH', d[p + 10:p + 14]) == (2, 0) \
                and d[p + 4:p + 10] == d[p + 14:p + 20]:
            return p
    return None


def parse_frames(d, p):
    frames = []
    while True:
        n = struct.unpack('>H', d[p:p + 2])[0]
        prev = len(frames[-1][1]) if frames else 0
        if not (prev <= n <= prev + 1) or n == 0:   # one more letter per frame, or a repeat (pause)
            break
        ents = [struct.unpack('>HHHH', d[p + 2 + 8 * i:p + 10 + 8 * i]) for i in range(n)]
        frames.append((p, ents)); p += 2 + 8 * n
    return frames, p
