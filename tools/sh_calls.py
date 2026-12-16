"""calls.py OV : every jsr in overlay OV with its target and the r4 constant (approximate data-flow)."""
import struct, sys, collections
d = open('work/files/VIRUS.BIN','rb').read(); idx = open('work/files/VIRUS.IDX','rb').read()
def load(n):
    sec, size = struct.unpack('>II', idx[n*8:n*8+8]); return d[sec*2048:sec*2048+size]
def calls(ov):
    H = lambda i: struct.unpack('>H', ov[i:i+2])[0] if i + 2 <= len(ov) else None
    L = lambda i: struct.unpack('>I', ov[i:i+4])[0] if i + 4 <= len(ov) else None
    reg = {}; out = []
    lit = set()
    for pc in range(0, len(ov) - 3, 2):
        w = H(pc)
        if w >> 12 == 9: lit.add(pc + 4 + (w & 0xff) * 2)
        elif w >> 12 == 0xD:
            t = (pc & ~3) + 4 + (w & 0xff) * 4; lit.add(t); lit.add(t + 2)
    for pc in range(0, len(ov) - 3, 2):
        if pc in lit: continue
        w = H(pc); top = w >> 12; rn = (w >> 8) & 15
        if w == 0x000b or (w & 0xF0FF) == 0x4F26: pass
        def setr(w):
            t = w >> 12; r = (w >> 8) & 15
            if t == 9: reg[r] = H(pc2 + 4 + (w & 0xff) * 2)
            elif t == 0xD: reg[r] = L(((pc2) & ~3) + 4 + (w & 0xff) * 4)
            elif t == 0xE: reg[r] = (w & 0xff) - 256 if w & 0x80 else w & 0xff
            elif t == 6 and (w & 15) == 3: reg[r] = reg.get((w >> 4) & 15)
            elif t == 7: reg[r] = None
        pc2 = pc
        if (w & 0xF0FF) == 0x400B:          # jsr @Rm
            tgt = reg.get(rn); pc2 = pc + 2; setr(H(pc + 2)); pc2 = pc
            out.append((pc, tgt, reg.get(4), reg.get(5), reg.get(6)))
            for r in (0, 1, 2, 3, 4, 5, 6, 7): reg.pop(r, None)
            continue
        if (w & 0xF000) == 0xB000:   # bsr: callee may clobber r0-r7 only
            for r in range(8): reg.pop(r, None)
            continue
        if w == 0x000b: reg.clear(); continue
        setr(w)
    return out
if __name__ == '__main__':
    ov = load(int(sys.argv[1])); c = calls(ov)
    cnt = collections.Counter(t for _, t, *_ in c if isinstance(t, int))
    for t, k in cnt.most_common(25): print(f'{t:08x} {k}')
