"""List NUL-terminated Shift-JIS text-box strings ('m####' prefix) that no script dump covers.
Usage: find_undumped.py work/files script"""
import json, glob, os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
files, script = sys.argv[1], sys.argv[2]
covered = {}
for p in glob.glob(os.path.join(script, 'x_*.json')):
    name = os.path.basename(p)[2:-5]
    name = name[::-1].replace('_', '.', 1)[::-1]
    covered[name] = [(e['off'], e['off'] + e['len']) for e in json.load(open(p, encoding='utf-8'))]
SJ = rb'[\x81-\x9f\xe0-\xef][\x40-\xfc]'
total = 0
for name in sorted(os.listdir(files)):
    if name == 'VIRUS.BIN' or os.path.isdir(os.path.join(files, name)):
        continue
    d = open(os.path.join(files, name), 'rb').read()
    cov = covered.get(name, [])
    for m in re.finditer(rb'm\d{4}(?:' + SJ + rb'|[\x20-\x7e])+?\x00', d):
        st = m.start()
        if any(a <= st < b for a, b in cov):
            continue
        raw = m.group()[:-1]
        t = raw.decode('shift_jis', errors='replace')
        if t.count('�') > 3 or len(raw) > 400:
            continue
        if not re.search('[぀-ヿ一-鿿]', t):
            continue
        total += 1
        print(f'{name} {st:#x} {len(m.group())} {t[:90]}')
print('total', total)
