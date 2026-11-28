"""Patch root-directory files in a MODE1/2352 track image, with EDC/ECC regenerated."""
import shutil, struct

SS = 2352
_f = [0] * 256; _b = [0] * 256; _edc = [0] * 256
for i in range(256):
    j = ((i << 1) ^ (0x11D if i & 0x80 else 0)) & 0xFF
    _f[i] = j; _b[i ^ j] = i
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    _edc[i] = e


def _ecc(sec, src0, maj_n, min_n, maj_mult, min_inc, dst0):
    size = maj_n * min_n
    for major in range(maj_n):
        index = (major >> 1) * maj_mult + (major & 1)
        a = b = 0
        for _ in range(min_n):
            t = sec[src0 + index]
            index += min_inc
            if index >= size:
                index -= size
            a ^= t; b ^= t; a = _f[a]
        a = _b[_f[a] ^ b]
        sec[dst0 + major] = a
        sec[dst0 + major + maj_n] = a ^ b


def bcd(n):
    return (n // 10) << 4 | n % 10


def make_sector(lba, data):
    s = bytearray(SS)
    s[0:12] = b'\x00' + b'\xff' * 10 + b'\x00'
    a = lba + 150
    s[12:16] = bytes([bcd(a // 4500), bcd(a // 75 % 60), bcd(a % 75), 1])
    s[16:16 + 2048] = data.ljust(2048, b'\0')
    e = 0
    for x in s[:0x810]:
        e = (e >> 8) ^ _edc[(e ^ x) & 0xFF]
    s[0x810:0x814] = struct.pack('<I', e)
    _ecc(s, 0xC, 86, 24, 2, 86, 0x81C)
    _ecc(s, 0xC, 52, 43, 86, 88, 0x8C8)
    return bytes(s)


def _read(f, lba, n=1):
    out = bytearray()
    for i in range(n):
        f.seek((lba + i) * SS + 16); out += f.read(2048)
    return bytes(out)


def _write(f, lba, data):
    for i in range(0, max(len(data), 1), 2048):
        f.seek((lba + i // 2048) * SS)
        f.write(make_sector(lba + i // 2048, data[i:i + 2048]))


def patch_image(src, dst, files):
    shutil.copyfile(src, dst)
    with open(dst, 'r+b') as f:
        f.seek(0, 2); end = f.tell() // SS
        pvd = bytearray(_read(f, 16))
        rlba, rsize = struct.unpack('<I', pvd[158:162])[0], struct.unpack('<I', pvd[166:170])[0]
        nsec = (rsize + 2047) // 2048
        root = bytearray(_read(f, rlba, nsec))
        i = 0; found = set()
        while i < len(root):
            ln = root[i]
            if ln == 0:
                i = (i // 2048 + 1) * 2048; continue
            name = '/' + root[i + 33:i + 33 + root[i + 32]].decode('latin1').split(';')[0]
            if name in files:
                data = files[name]
                lba = struct.unpack('<I', root[i + 2:i + 6])[0]
                old = struct.unpack('<I', root[i + 10:i + 14])[0]
                if (len(data) + 2047) // 2048 > (old + 2047) // 2048:
                    lba = end; end += (len(data) + 2047) // 2048
                    print(f'  {name}: relocated to LBA {lba} ({len(data)} bytes)')
                else:
                    print(f'  {name}: in place at LBA {lba} ({len(data)} bytes)')
                _write(f, lba, data)
                root[i + 2:i + 10] = struct.pack('<I', lba) + struct.pack('>I', lba)
                root[i + 10:i + 18] = struct.pack('<I', len(data)) + struct.pack('>I', len(data))
                found.add(name)
            i += ln
        missing = set(files) - found
        if missing:
            raise SystemExit(f'not in root directory: {missing}')
        _write(f, rlba, bytes(root))
        pvd[80:88] = struct.pack('<I', end) + struct.pack('>I', end)
        _write(f, 16, bytes(pvd))
