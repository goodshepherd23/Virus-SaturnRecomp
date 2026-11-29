"""Dump the Japanese text that lives outside VIRUS.BIN to script/x_<FILE>.json.

  python -X utf8 tools/dump_extra.py work/files script

Pointer-based files (strings reached through 32-bit absolute pointers) use the load address below.
ITEMDATA.BIN is a table of 40-byte records with a fixed 20-byte name field at +8.
Entries have the same shape as the VIRUS.BIN dumps, plus "fixed": true for fixed-width fields.
"""
import json, os, re, struct, sys
from dump_script import decode, loose_boxes

SJ = rb'[\x81-\x9f\xe0-\xef][\x40-\xfc]'
JPCHARS = re.compile('[぀-ヿ一-鿿]')

POINTER_FILES = {
    '1ST_READ.PRG': 0x06004000,
    'DICTIO.BIN': 0x00280000,
    'TESHMES.BIN': 0x00293000,
    'POLMAP.BIN': 0x002D0000,
    'POLMAP2.BIN': 0x002DC000,
    'AIS_PROG.BIN': 0x002D0000,
    'SUBXPROG.BIN': 0x002D0000,
    'S18BPROG.BIN': 0x002D0000,
}
for n in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 16, 17, 18, 19, 23, 24):
    POINTER_FILES[f'S{n}PROG.BIN'] = 0x002D0000


# Byte ranges that are data, not text (never touch), and fixed-stride string tables (keep in place).
SKIP = {'1ST_READ.PRG': [(0x4A584, 0x4A588)]}            # '/趙': 4 data bytes, translating it broke boot
TABLES = {'1ST_READ.PRG': [(0xED9C, 0xEE08), (0x10C48, 0x10C78), (0x123AC, 0x123B8),
                           (0x1338C, 0x1344C), (0x2F2E4, 0x2F368)]}   # command/menu/genre/RAM/save labels


def in_ranges(off, ranges):
    return any(a <= off < b for a, b in ranges)


def pointer_strings(d, base):
    refs = {}
    for i in range(0, len(d) - 3, 2):
        p = struct.unpack('>I', d[i:i + 4])[0] - base
        if 0 <= p < len(d):
            refs.setdefault(p, []).append(i)
    out = []
    seen = set()
    for m in re.finditer(rb'(?:' + SJ + rb'|[\x20-\x7e])+\x00', d):
        st = m.start()
        if st not in refs or not re.search(SJ, m.group()):
            continue
        jp = decode(m.group()[:-1])
        if jp is None or len(JPCHARS.findall(jp)) < 1:
            continue
        end = m.end()
        while end < len(d) and end % 4 and d[end] == 0:
            end += 1
        seen.add(st)
        out.append({'off': st, 'len': end - st, 'refs': refs[st], 'jp': jp, 'en': ''})
    out += list(loose_boxes(d, refs, seen))
    return out


ITEM_RECORDS = 89          # 40-byte records (name field at +8, 20 bytes)
ITEM_DESC_AREA = 0xDE8     # then 89 descriptions, back to back, NUL-terminated, in record order


def itemdata(d):
    out = []
    for r in range(0, ITEM_RECORDS * 40, 40):
        raw = d[r + 8:r + 28].split(b'\0')[0]
        out.append({'off': r + 8, 'len': 20, 'refs': [], 'fixed': True,
                    'jp': raw.decode('shift_jis', 'replace'), 'en': ''})
    off = ITEM_DESC_AREA
    for n in range(ITEM_RECORDS):
        end = d.index(b'\0', off)
        out.append({'off': off, 'len': end + 1 - off, 'refs': [], 'seq': True,
                    'jp': d[off:end].decode('shift_jis', 'replace'), 'en': ''})
        off = end + 1
    return out


def main(files, outdir):
    total = 0
    jobs = {**{k: ('ptr', v) for k, v in POINTER_FILES.items()}, 'ITEMDATA.BIN': ('fixed', 0)}
    for name, (kind, base) in jobs.items():
        d = open(os.path.join(files, name), 'rb').read()
        ents = pointer_strings(d, base) if kind == 'ptr' else itemdata(d)
        ents = [e for e in ents if not in_ranges(e['off'], SKIP.get(name, []))]
        for e in ents:
            if in_ranges(e['off'], TABLES.get(name, [])):
                e['fixed'] = True
        path = os.path.join(outdir, 'x_' + name.replace('.', '_') + '.json')
        if os.path.exists(path):
            old = {e['off']: e['en'] for e in json.load(open(path, encoding='utf-8'))}
            for e in ents:
                e['en'] = old.get(e['off'], '')
        json.dump(ents, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        total += len(ents)
        print(f'{name:14s} base {base:#010x} strings {len(ents)}')
    print('total', total)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
