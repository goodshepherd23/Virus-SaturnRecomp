"""Apply every workflow batch (script/batches/w_ovNN_START.tsv), then propagate duplicates and report.

  python -X utf8 tools/merge_all.py
"""
import glob, json, os, re, subprocess, sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(root)
chunks = {f'{c["ov"]}:{c["start"]}': c for c in json.load(open('script/chunk_list.json'))
          + (json.load(open('script/chunk_list_x.json')) if os.path.exists('script/chunk_list_x.json') else [])}
bad, missing = [], []
for key, c in sorted(chunks.items(), key=lambda kv: (str(kv[1]['ov']).zfill(2), kv[1]['start'])):
    f = f'script/batches/w_ov{str(c["ov"]).zfill(2)}_{c["start"]}.tsv'
    if not os.path.exists(f):
        missing.append(f); continue
    chk = subprocess.run([sys.executable, '-X', 'utf8', 'tools/check_batch.py', str(c['ov']), f,
                          str(c['start']), str(c['end'])], capture_output=True, text=True, encoding='utf-8')
    if chk.stdout.strip() != 'OK':
        bad.append((f, chk.stdout.strip().splitlines()[:5]))
    subprocess.run([sys.executable, '-X', 'utf8', 'tools/apply_tr.py', str(c['ov']), f], check=True,
                   capture_output=True)
subprocess.run([sys.executable, '-X', 'utf8', 'tools/propagate.py'], check=True)
print(f'missing batch files: {len(missing)}', *missing[:10], sep='\n  ')
print(f'batches with checker problems: {len(bad)}')
for f, p in bad:
    print(' ', f, *p, sep='\n    ')
KANJI = re.compile('[一-鿿぀-ヿ]')
sys.path.insert(0, 'tools')
from scriptpath import all_paths
left = [(k, i, e['jp'][:40]) for k in all_paths()
        for i, e in enumerate(json.load(open(k, encoding='utf-8')))
        if not e['en'] and KANJI.search(e['jp'])]
print(f'untranslated lines with Japanese text: {len(left)}', *left[:10], sep='\n  ')
