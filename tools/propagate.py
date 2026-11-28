"""Copy each translated line to every identical untranslated Japanese line in all scenes."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from scriptpath import all_paths

paths = all_paths()
data = [json.load(open(p, encoding='utf-8')) for p in paths]
known = {}
for sc in data:
    for e in sc:
        if e['en']:
            known.setdefault(e['jp'], e['en'])
filled = 0
for p, sc in zip(paths, data):
    changed = False
    for e in sc:
        if not e['en'] and e['jp'] in known:
            e['en'] = known[e['jp']]; filled += 1; changed = True
    if changed:
        json.dump(sc, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
done = sum(1 for sc in data for e in sc if e['en'])
total = sum(len(sc) for sc in data)
uniq_left = len({e['jp'] for sc in data for e in sc if not e['en']})
print(f'filled {filled}; {done}/{total} entries translated; {uniq_left} unique lines left')
