"""Decode Virus ADPCM.DAT voice clips (AIFF-C 'APCM' = CD-XA 4-bit mono ADPCM, 18.9 kHz) to WAV."""
import struct, wave, sys, os
K0 = (0, 60, 115, 98); K1 = (0, 0, -52, -55)

def clips(dat, idx):
    n = len(idx) // 4
    offs = struct.unpack('>%dI' % n, idx)
    for i, s in enumerate(offs):
        o = s * 2048
        if dat[o:o+4] != b'FORM': continue
        size = struct.unpack('>I', dat[o+4:o+8])[0]
        yield i, dat[o:o+8+size]

def parse(form):
    p = 12; comm = data = None
    while p + 8 <= len(form):
        cid = form[p:p+4]; sz = struct.unpack('>I', form[p+4:p+8])[0]
        body = form[p+8:p+8+sz]
        if cid == b'COMM': comm = body
        elif cid == b'APCM': data = body
        p += 8 + sz + (sz & 1)
    ch, frames = struct.unpack('>HI', comm[:6])
    e = struct.unpack('>H', comm[8:10])[0]; m = struct.unpack('>Q', comm[10:18])[0]
    rate = round(m * 2.0 ** (e - 16383 - 63))
    return ch, frames, rate, data

def decode(data, frames):
    out = []; h1 = h2 = 0
    # APCM body starts with an 8-byte offset/blocksize pair like SSND
    # groups come 18 to a 2324-byte XA Form 2 sector payload (2304 bytes + 20 bytes padding)
    starts = [8 + (k // 18) * 2324 + (k % 18) * 128 for k in range(len(data) // 128 + 1)]
    for g in starts:
        grp = data[g:g+128]
        if len(grp) < 128: break
        for u in range(8):
            prm = grp[4 + u]
            f = (prm >> 4) & 3; sh = prm & 15
            for j in range(28):
                b = grp[16 + j*4 + (u >> 1)]
                nib = (b >> 4) if (u & 1) else (b & 15)
                s = (nib << 12) & 0xFFFF
                if s & 0x8000: s -= 0x10000
                s >>= sh
                s += (h1 * K0[f] + h2 * K1[f] + 32) >> 6
                s = max(-32768, min(32767, s))
                h2, h1 = h1, s
                out.append(s)
    return out[:frames]

def to_wav(path, pcm, rate):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(struct.pack('<%dh' % len(pcm), *pcm))

if __name__ == '__main__':
    src, outdir = sys.argv[1], sys.argv[2]
    pick = set(int(x) for x in sys.argv[3:]) if len(sys.argv) > 3 else None
    dat = open(os.path.join(src, 'ADPCM.DAT'), 'rb').read(); idx = open(os.path.join(src, 'ADPCM.IDX'), 'rb').read()
    os.makedirs(outdir, exist_ok=True)
    for i, form in clips(dat, idx):
        if pick and i not in pick: continue
        ch, frames, rate, data = parse(form)
        to_wav(os.path.join(outdir, 'v%04d.wav' % i), decode(data, frames), rate)
