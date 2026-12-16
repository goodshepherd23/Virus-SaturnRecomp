"""build_cues.py movies.jsonl out.json [names...] : draft subtitle cues for spoken movies from the hidden boxes.
Each movie: find its anchor boxes (unshown, high score), rematch every speech segment inside that box range,
merge consecutive segments of one box into a cue carrying the box's English. Segments with no box -> 'todo'."""
import json, glob, os, re, sys, textwrap
sys.path.insert(0, 'tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_match import norm, grams
from subs_view import speech
from msg_reach import reach
sys.stdout.reconfigure(encoding='utf-8')
EN = json.load(open('kit/patch/english.json', encoding='utf-8'))
ents = []
for fn in sorted(glob.glob('script/ov*.json')):
    n = int(os.path.basename(fn)[2:4])
    st, _, _ = reach(n)
    en = {o: t for o, c, t in EN.get(f'ov{n:02d}', [])}
    for i, e in enumerate(json.load(open(fn, encoding='utf-8'))):
        if isinstance(e, dict) and e.get('jp'):
            ents.append(dict(ov=n, i=i, jp=e['jp'], g=grams(norm(e['jp'])), shown=st[i][1], en=en.get(e['off'], '')))
inv = {}
for k, e in enumerate(ents):
    for g in e['g']: inv.setdefault(g, []).append(k)

def score(t, pool=None):
    g = grams(norm(t)); hits = {}
    for x in g:
        for k in inv.get(x, ()):
            if pool is None or k in pool: hits[k] = hits.get(k, 0) + 1
    if not hits or not g: return 0.0, None
    k = max(hits, key=lambda k: (hits[k], not ents[k]['shown'], -len(ents[k]['g'])))
    return hits[k] / len(g), k

def clean(t):
    t = re.sub(r'\{(?:m\d+|c\d|\||z\d+|g\d+|u|n)\}', '', t)
    t = re.sub(r'\{[^}]*\}', '', t).replace('\n', ' ')
    return re.sub(r'\s+', ' ', t).strip()

def wrap(t, w=44):
    return textwrap.wrap(t, w)

def cues_for(segs):
    sc = [(s, *score(s['t'])) for s in segs]
    anchors = [k for s, v, k in sc if k is not None and v >= 0.75 and not ents[k]['shown']]
    if not anchors: return None, sc
    ov = max(set(ents[k]['ov'] for k in anchors), key=lambda o: sum(ents[k]['ov'] == o for k in anchors))
    idxs = [ents[k]['i'] for k in anchors if ents[k]['ov'] == ov]
    lo, hi = min(idxs) - 3, max(idxs) + 3
    pool = {k for k, e in enumerate(ents) if e['ov'] == ov and lo <= e['i'] <= hi}
    rows = []
    for s in segs:
        v, k = score(s['t'], pool)
        rows.append(dict(s=s['s'], e=s['e'], t=s['t'], score=round(v, 2), box=(f"ov{ov:02d}:{ents[k]['i']}" if k is not None and v >= 0.5 else None),
                         en=clean(ents[k]['en']) if k is not None and v >= 0.5 else None))
    return rows, sc

if __name__ == '__main__':
    out = {}
    want = set(sys.argv[3:])
    for l in open(sys.argv[1], encoding='utf-8'):
        d = json.loads(l)
        if want and d['file'] not in want: continue
        sp = speech(d['segs'])
        if not sp: continue
        rows, _ = cues_for(sp)
        out[d['file']] = dict(dur=d['dur'], rows=rows)
    json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for f, v in out.items():
        r = v['rows']
        if r is None: print(f'{f:16s} NO ANCHOR'); continue
        todo = sum(1 for x in r if x['box'] is None)
        print(f'{f:16s} segs {len(r):3d} boxes {len({x["box"] for x in r if x["box"]}):3d} todo {todo}')
