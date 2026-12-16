"""find_box.py "jp text" [...] : top box matches (overlay:index, shown?, score, jp, English)."""
import os, sys
sys.path.insert(0, 'tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_match import norm, grams
import subs_draft as B
sys.stdout.reconfigure(encoding='utf-8')
for q in sys.argv[1:]:
    g = grams(norm(q)); hits = {}
    for x in g:
        for k in B.inv.get(x, ()): hits[k] = hits.get(k, 0) + 1
    print('##', q)
    for k in sorted(hits, key=lambda k: -hits[k])[:4]:
        e = B.ents[k]
        print(f"  ov{e['ov']:02d}:{e['i']} {'SHOWN' if e['shown'] else 'hidden'} {hits[k]/len(g):.2f} {e['jp'][5:60]} || {B.clean(e['en'])[:110]}")
