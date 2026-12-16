"""classify.py movies.jsonl : per movie, how much speech strongly matches SHOWN vs hidden boxes (len-weighted)."""
import json, os, sys
sys.path.insert(0, 'tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_match import norm, grams
from subs_view import speech
import subs_draft as B
sys.stdout.reconfigure(encoding='utf-8')
res = {}
for l in open(sys.argv[1], encoding='utf-8'):
    d = json.loads(l); sp = speech(d['segs'])
    if not sp: continue
    sh = hid = none = 0.0
    for s in sp:
        g = grams(norm(s['t'])); w = s['e'] - s['s']
        hits = {}
        for x in g:
            for k in B.inv.get(x, ()): hits[k] = hits.get(k, 0) + 1
        if len(g) < 4 or not hits: none += w; continue
        top = max(hits.values())
        if top / len(g) < 0.7: none += w; continue
        best = [k for k in hits if hits[k] == top]
        if any(not B.ents[k]['shown'] for k in best): hid += w
        else: sh += w
    tot = sh + hid + none
    res[d['file']] = (sh / tot, hid / tot, none / tot)
    print(f"{d['file']:18s} shown {sh/tot:4.0%} hidden {hid/tot:4.0%} none {none/tot:4.0%}")
