"""merge_subs.py aligned.json manual.json root [aligned.json manual.json root ...] : write kit/patch/subtitles.json movies.
root = folder holding the AVIs named in aligned.json (sizes and sha1 come from there). Existing movies whose sha1
is not touched are kept; 'keep_existing' [a, b] keeps the old cues inside a..b seconds and fills the rest."""
import json, hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_align import finish
P = 'kit/patch/subtitles.json'
D = json.load(open(P, encoding='utf-8'))
old = {m['sha1']: m for m in D['movies']}
args = sys.argv[1:]
for a in range(0, len(args), 3):
    al = json.load(open(args[a], encoding='utf-8')); man = json.load(open(args[a+1], encoding='utf-8')); root = args[a+2]
    for f, v in al.items():
        o = man.get(f, {})
        if o.get('skip'): continue
        path = os.path.join(root, f); raw = open(path, 'rb').read(); sha = hashlib.sha1(raw).hexdigest()
        drop = set(o.get('drop', [])); rt = o.get('retime', {})
        raw_cues = []
        for c in v['cues']:            # undo finish()'s -0.1 s / +0.5 s; finish() runs again below
            if c[3] in drop: continue
            s, e = c[0] / 1000 + 0.1, max(c[0] / 1000 + 0.1, c[1] / 1000 - 0.5)
            if c[3] in rt:
                s = rt[c[3]][0] if rt[c[3]][0] is not None else s
                e = rt[c[3]][1] if rt[c[3]][1] is not None else e
            raw_cues.append([s, e, c[2]])
        raw_cues += [[s, e, t] for s, e, t in o.get('add', [])]
        if 'keep_existing' in o:
            lo, hi = o['keep_existing']; prev = old[sha]['cues']
            raw_cues = [c for c in raw_cues if c[0] < lo or c[0] > hi]
            kept = [[s / 1000, e / 1000, t] for s, e, t in prev if lo * 1000 <= s <= hi * 1000]
            fin = finish(raw_cues) + [[int(s * 1000), int(e * 1000), t] for s, e, t in kept]
            fin = sorted(fin)
            for k in range(len(fin) - 1):            # no overlaps after the merge
                fin[k][1] = min(fin[k][1], fin[k+1][0] - 150)
        else:
            fin = finish(raw_cues)
        fin = [[int(s), int(e), t] for s, e, t, *_ in fin if e > s]
        for a, s, e, t in o.get('edit', []):   # reviewed fixes, in final ms (after the timing rules)
            hit = [c for c in fin if c[0] == a] if a is not None else []
            if a is not None and len(hit) != 1: raise SystemExit(f'{f}: no cue at {a} ms to edit')
            if a is not None: fin.remove(hit[0])
            if s is not None: fin.append([s, e, t if t is not None else hit[0][2]])
        fin.sort()
        if not fin: continue
        name = os.path.basename(f)
        old[sha] = dict(name=name, size=len(raw), sha1=sha, cues=fin)
D['movies'] = sorted(old.values(), key=lambda m: (m['name'], m['sha1']))
open(P, 'w', encoding='utf-8', newline='').write(json.dumps(D, separators=(',', ':'), ensure_ascii=True))
print('movies', len(D['movies']), 'cues', sum(len(m['cues']) for m in D['movies']))
