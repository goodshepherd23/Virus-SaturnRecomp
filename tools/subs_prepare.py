"""Add speech that has no text box to script/subtitles.json (keeps existing English).

  subs_prepare.py movies <match.json> [name...]   # movies: listed names (or all with any unmatched segment)
  subs_prepare.py voices <match.json>              # voice clips: v0123.wav -> key "123"

A segment is taken when its match score is under THRESH. Times are in ms; a line shows for at least
1.2 s and ends 0.4 s after the speech, but never runs into the next line."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, 'script', 'subtitles.json')
THRESH = 0.5

kind, match = sys.argv[1], json.load(open(sys.argv[2], encoding='utf-8'))
only = set(sys.argv[3:])
subs = json.load(open(PATH, encoding='utf-8')) if os.path.exists(PATH) else {'movies': {}, 'voices': {}}
added = 0
for f, d in match.items():
    if only and f not in only:
        continue
    segs = [s for s in d['segs'] if only or s['score'] < THRESH]
    if not segs:
        continue
    key = f if kind == 'movies' else str(int(f[1:5]))
    old = {c['s']: c for c in subs[kind].get(key, [])}
    cues = []
    for i, s in enumerate(segs):
        a = max(0, int(s['s'] * 1000) - 100)
        b = int(s['e'] * 1000) + 400
        b = max(b, a + 1200)
        if i + 1 < len(segs):
            b = min(b, int(segs[i + 1]['s'] * 1000) - 150)
        c = old.get(a, {'s': a, 'e': b, 'jp': s['t'], 'en': ''})
        cues.append(c)
    subs[kind][key] = cues
    added += len(cues)
json.dump(subs, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'{kind}: {added} lines in {PATH}')
