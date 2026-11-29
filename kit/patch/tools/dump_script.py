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
    seen = set()
    for m in re.finditer(rb'(?:' + SJ + rb'|[\x20-\x7e])+\x00', ov):
        st = m.start()
        if st % 4 or st not in refs or not re.search(SJ, m.group()):
            continue
        end = m.end()
        while end < len(ov) and end % 4 and ov[end] == 0:
            end += 1
        jp = decode(m.group()[:-1])
        if jp is None:
            continue
        seen.add(st)
        yield {'off': st, 'len': end - st, 'refs': refs[st], 'jp': jp, 'en': ''}
    yield from loose_boxes(ov, refs, seen)


def decode(raw):
    """Shift-JIS; lines with NEC extension characters (e.g. the 'II' in U-10 Kirk's name, 0x8755) fall back
    to cp932 so every other line keeps exactly the text (and checksum) it always had."""
    try:
        return raw.decode('shift_jis')
    except UnicodeDecodeError:
        try:
            return raw.decode('cp932')
        except UnicodeDecodeError:
            return None


BOX = re.compile(rb'(?:qz\d\d)?m\d{4}(?:' + SJ + rb'|[\x20-\x7e])+?\x00')


def after_pointer(d, st):
    """True when a big-endian RAM pointer (0x0028xxxx-0x002Fxxxx or 0x060xxxxx) ends 1 or 2 bytes before st."""
    for k in (4, 5):
        if st >= k:
            a, b = d[st - k], d[st - k + 1]
            if (a == 0 and 0x28 <= b <= 0x2F) or (a == 0x06 and b <= 0x0F):
                return True
    return False


def loose_boxes(d, refs, seen=()):
    """Text-box strings ('m####...') the plain scan missed: ones no 32-bit pointer reaches (the game finds
    them another way; translated in place, "fixed", never moved) and pointed-to ones whose run the scan
    started a byte early (a pointer's last byte that happens to be ASCII)."""
    for m in BOX.finditer(d):
        st = m.start()
        # a real start: after a NUL, after a pointer, or anywhere a control byte rules out the tail of text
        if st in seen or not (st == 0 or d[st - 1] == 0 or after_pointer(d, st) or
                              any(b < 0x20 for b in d[max(0, st - 4):st])):
            continue
        jp = decode(m.group()[:-1])
        if jp is None or not re.search('[\u3040-\u30ff\u4e00-\u9fff]', jp):
            continue
        end = m.end()
        while end < len(d) and end % 4 and d[end] == 0:
            end += 1
        if st in refs:
            yield {'off': st, 'len': end - st, 'refs': refs[st], 'jp': jp, 'en': ''}
        else:
            yield {'off': st, 'len': end - st, 'refs': [], 'jp': jp, 'en': '', 'fixed': True}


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
