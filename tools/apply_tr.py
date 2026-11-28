"""Merge a translation batch into script/ovNN.json.

  python tools/apply_tr.py <ov number> <batch.tsv>

batch lines: <entry index> TAB <English>   (use \\n for a forced line break)
Lines starting with # are ignored. Each entry's Japanese is checked against an
optional third column (first 6 chars) so a batch can't land on the wrong line.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from scriptpath import json_path

ov, batch = sys.argv[1], sys.argv[2]
path = json_path(ov)
e = json.load(open(path, encoding='utf-8'))
n = 0
for ln in open(batch, encoding='utf-8'):
    ln = ln.rstrip('\n')
    if not ln.strip() or ln.startswith('#'):
        continue
    cols = ln.split('\t')
    i, en = int(cols[0]), cols[1].replace('\\n', '\n')
    if len(cols) > 2 and not e[i]['jp'].startswith(cols[2]):
        raise SystemExit(f'line {i}: expected {cols[2]!r}, found {e[i]["jp"][:12]!r}')
    e[i]['en'] = en
    n += 1
json.dump(e, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'{path}: {n} lines applied, {sum(1 for x in e if x["en"])}/{len(e)} translated')
