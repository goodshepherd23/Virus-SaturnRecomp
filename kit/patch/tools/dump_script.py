"""Dump every pointed-to Shift-JIS string in VIRUS.BIN to script/ovNN.json.

Each entry: {"off": byte offset in overlay, "len": bytes incl. padding,
"refs": [pointer offsets], "jp": text, "en": ""}.
"""
import json, os, re, struct, sys

BASE = 0x002A0000
SJ = rb'[\x81-\x9f\xe0-\xef][\x40-\xfc]'


def overlays(files):
    d = open(os.path.join(files, 'VIRUS.BIN'), 'rb').read()
    idx = open(os.path.join(files, 'VIRUS.IDX'), 'rb').read()
    for i in range(0, len(idx), 8):
        sec, size = struct.unpack('>II', idx[i:i + 8])
        yield d[sec * 2048:sec * 2048 + size]


def strings(ov):
    refs = {}
    for i in range(0, len(ov) - 3, 2):
        p = struct.unpack('>I', ov[i:i + 4])[0]
        if BASE <= p < BASE + len(ov):
            refs.setdefault(p - BASE, []).append(i)
    for m in re.finditer(rb'(?:' + SJ + rb'|[\x20-\x7e])+\x00', ov):
        st = m.start()
        if st % 4 or st not in refs or not re.search(SJ, m.group()):
            continue
        end = m.end()
        while end < len(ov) and end % 4 and ov[end] == 0:
            end += 1
        raw = m.group()[:-1]
        try:
            jp = raw.decode('shift_jis')
        except UnicodeDecodeError:
            continue
        yield {'off': st, 'len': end - st, 'refs': refs[st], 'jp': jp, 'en': ''}


def main(files, outdir):
    os.makedirs(outdir, exist_ok=True)
    total = 0
    for k, ov in enumerate(overlays(files)):
        ents = list(strings(ov))
        total += len(ents)
        path = os.path.join(outdir, f'ov{k:02d}.json')
        if os.path.exists(path):  # keep existing translations
            old = {e['off']: e.get('en', '') for e in json.load(open(path, encoding='utf-8'))}
            for e in ents:
                e['en'] = old.get(e['off'], '')
        json.dump(ents, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('strings', total)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
