"""Apply translations of unique new lines (work/new_unique.json ids) to every untranslated entry with that
Japanese text.  Usage: apply_new.py <unique.json> <batch.tsv>..."""
import json, glob, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
force = '--force' in sys.argv
if force:
    sys.argv.remove('--force')
ids = json.load(open(sys.argv[1], encoding='utf-8'))
tr = {}
for p in sys.argv[2:]:
    for line in open(p, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line.strip():
            continue
        k, en = line.split('\t', 1)
        if not all(32 <= ord(c) < 127 for c in en):
            raise SystemExit(f'{k}: non-ASCII in English: {en!r}')
        tr[ids[k]] = en
done = 0
for p in sorted(glob.glob(os.path.join(ROOT, 'script', 'ov*.json')) + glob.glob(os.path.join(ROOT, 'script', 'x_*.json'))):
    ents = json.load(open(p, encoding='utf-8'))
    ch = 0
    for e in ents:
        if (force or not e['en']) and e['jp'] in tr and e['en'] != tr[e['jp']]:
            e['en'] = tr[e['jp']]; ch += 1
    if ch:
        json.dump(ents, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        done += ch
missing = [k for k, jp in ids.items() if jp not in tr]
print(f'applied {done} entries from {len(tr)} translations; missing ids: {missing}')
