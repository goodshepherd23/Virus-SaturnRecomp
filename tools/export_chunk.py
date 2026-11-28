"""Print a chunk of a scene for translation.

  python -X utf8 tools/export_chunk.py <ov> <start> <end>

Lines marked TODO need translating; others are shown (with existing English) for context only.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from scriptpath import json_path

ov, start, end = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
todo = set(json.load(open('script/chunks.json', encoding='utf-8'))[f'{ov}:{start}:{end}'])
e = json.load(open(json_path(ov), encoding='utf-8'))
show = sorted({j for i in todo for j in range(i - 3, i + 4) if 0 <= j < len(e)})
for n, i in enumerate(show):
    if n and i != show[n - 1] + 1:
        print('     ...')
    x = e[i]
    tag = 'TODO' if i in todo else 'ctx '
    print(f'{tag} {i}\t{x["jp"]}' + (f'\n     = {x["en"]}' if x['en'] and tag != 'TODO' else ''))
