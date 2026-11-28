"""Rebuild the chapter title cards (SKANSnn.BIN) with English in place of 感染 ("Infection").

  py -3.14 tools/cards.py work/files out_dir [font.ttf]

Each card: glyphs 0 and 1 (感, 染) become "Infec" and "tion" drawn in the card style (white with a dark
outline, letter pixels mapped to the card's own palette, index 0 = transparent around them). Line 1 is
re-centred in every typewriter frame. Everything else (background, palette, other letters) is untouched.
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(__file__))
import cardfont, lzss, skans

FONT = r'C:\Windows\Fonts\seguisb.ttf'   # closest installed match to the original lettering; swap freely
PARTS = ('Infec', 'tion')
CAP = 15                                 # capital height in pixels, matched to "Blue Metal"
GAP = 5                                  # space between "Infection" and "#nn"


def blocks_of(d):
    out, pos = [], 0
    while pos + 4 <= len(d):
        s = struct.unpack('>I', d[pos:pos + 4])[0]
        if s == 0 or pos + 4 + s > len(d):
            break
        out.append([pos, d[pos + 4:pos + 4 + s]]); pos += 4 + s
    return out, d[pos:]


def quantize(img, pal):
    """RGBA -> 8bpp indices into pal (5-bit BGR words). Transparent -> 0; index 0 never used for ink."""
    rgb = [((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in pal]
    img = img.crop(img.getbbox())            # tight to the ink; texture padding goes on the right only
    # white text + dark outline: use only near-grey palette entries so edges don't pick up tinted colours
    neutral = [i for i in range(1, 256) if max(rgb[i]) - min(rgb[i]) <= 24] or list(range(1, 256))
    w = (img.width + 7) & ~7
    out = bytearray(w * img.height)
    cache = {}
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = img.getpixel((x, y))
            if a < 128:
                continue
            key = (r, g, b)
            if key not in cache:
                cache[key] = min(neutral, key=lambda i: (rgb[i][0] - r) ** 2 + (rgb[i][1] - g) ** 2
                                 + (rgb[i][2] - b) ** 2)
            out[y * w + x] = cache[key]
    return w, img.height, bytes(out), img.width


def rebuild(d, font=FONT):
    gp, glyphs = skans.find_glyph_block(d)
    if gp is None:
        return None, 'no 8bpp glyph block'
    blocks, trailer = blocks_of(d)
    gi = [b[0] for b in blocks].index(gp)
    pal_payload = blocks[gi + 1][1]
    pal = [struct.unpack('>H', pal_payload[4 + 2 * i:6 + 2 * i])[0] for i in range(256)]
    sp = skans.find_script(d)
    frames, _ = skans.parse_frames(d, sp)
    final = {e[0]: e for e in frames[-1][1]}
    # line 1 = glyphs 0..4 (感 染 # n n); keep its centre
    line1 = [final[g] for g in range(5)]
    widths = {g: glyphs[g][0] for g in range(len(glyphs))}
    left = line1[0][2]
    right = line1[4][2] + widths[4]
    centre = (left + right) / 2
    base = max(final[g][3] + glyphs[g][1] for g in (2, 3, 4))      # bottom of "#nn"
    new = [quantize(cardfont.render(t, font, CAP), pal) for t in PARTS]
    rest_w = right - line1[2][2]                                     # "#nn" span, unchanged
    ink0, ink1 = new[0][3], new[1][3]
    total = ink0 - 1 + ink1 + GAP + rest_w                           # parts overlap by the 1-px outline
    x0 = int(round(centre - total / 2))
    pos = {0: (x0, base - new[0][1]), 1: (x0 + ink0 - 1, base - new[1][1])}
    shift = (x0 + ink0 - 1 + ink1 + GAP) - line1[2][2]
    # glyph block
    gl = [list(g) for g in glyphs]
    gl[0], gl[1] = list(new[0][:3]), list(new[1][:3])
    # keep each glyph's own type word (letters are 0x0400; card 4 also holds 0x0420/0x0430 full-screen images)
    old, _ = lzss.decompress(d, gp + 8, struct.unpack('>I', d[gp + 4:gp + 8])[0] & 0xFFFFFF)
    types, p = [], 2
    for _ in range(struct.unpack('>H', old[:2])[0]):
        t, w, h = struct.unpack('>HHH', old[p:p + 6]); types.append(t); p += 6 + w * h
    raw = struct.pack('>H', len(gl)) + b''.join(struct.pack('>HHH', t, w, h) + px for t, (w, h, px) in zip(types, gl))
    payload = struct.pack('>I', 0x01000000 | len(raw)) + lzss.compress(raw)   # method 1 (LZSS), u24 size
    blocks[gi][1] = payload + b'\0' * (-len(payload) % 4)    # blocks stay 4-byte aligned like the original
    # script: every frame entry for glyphs 0..4
    d2 = bytearray(d)
    for fpos, ents in frames:
        for k, (g, sz, x, y) in enumerate(ents):
            if g in pos:
                w, h = new[g][0], new[g][1]
                nx, ny = pos[g]; nsz = (w // 8) << 8 | h
            elif 2 <= g <= 4:
                nx, ny, nsz = x + shift, y, sz
            else:
                continue
            struct.pack_into('>HHHH', d2, fpos + 2 + 8 * k, g, nsz, nx, ny)
    si = max(i for i, b in enumerate(blocks) if b[0] <= sp)
    blocks[si][1] = bytes(d2[blocks[si][0] + 4:blocks[si][0] + 4 + len(blocks[si][1])])
    out = b''.join(struct.pack('>I', len(p)) + p for _, p in blocks) + trailer
    return out, f'line1 x {left}->{x0}, "#" shifted {shift:+d} px, glyphs {new[0][0]}x{new[0][1]} + {new[1][0]}x{new[1][1]}'


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    font = sys.argv[3] if len(sys.argv) > 3 else FONT
    os.makedirs(dst, exist_ok=True)
    for k in range(1, 7):
        name = f'SKANS0{k}.BIN'
        data, msg = rebuild(open(os.path.join(src, name), 'rb').read(), font)
        print(name, msg)
        if data:
            open(os.path.join(dst, name), 'wb').write(data)
