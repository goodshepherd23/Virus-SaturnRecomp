"""List voice clips whose speech has no text box (whole-clip match against the script).

  subs_voices.py <voices.jsonl> [thresh]

A clip counts as boxed when its whole transcript scores >= thresh (0.5) against the script. English,
numbers and clips with under 4 Japanese characters are skipped (gasps, counts, the English briefings)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_view import speech
from subs_match import load_script, build_index, best, norm

sys.stdout.reconfigure(encoding='utf-8')
thresh = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
wins, inv = build_index(load_script())
for l in open(sys.argv[1], encoding='utf-8'):
    d = json.loads(l)
    segs = speech(d['segs'])
    text = ''.join(s['t'] for s in segs)
    if len(norm(text)) < 4:
        continue
    sc, row = best(text, wins, inv)
    if sc < thresh:
        print(f"{d['file'][1:5]}\t{sc:.2f}\t{d['dur']}\t{text}\t{(row and row[3][:50]) or ''}")
