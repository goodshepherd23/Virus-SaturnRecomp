"""Match Whisper transcripts against the game script, to find speech that has no text box.

  subs_match.py <transcripts.jsonl> <out.json>

For each speech segment: the best containment score (share of its character bigrams found in a window of
up to 4 consecutive script entries) and where. Segments scoring under ~0.5 are probably not on screen."""
import json, glob, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_view import speech

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUNCT = re.compile(r'[\s　、。！？!?「」『』（）()・…ー～〜―\-,.、「」"\'：:；;]')
KATA = {chr(c): chr(c - 0x60) for c in range(0x30A1, 0x30F7)}


def norm(t):
    t = re.sub(r'\}1(.*?)\}2(.*?)\}', r'\1\2', t)       # furigana: keep base text and the spoken reading
    t = re.sub(r'[\x00-\x7f]', '', t)                    # control codes and ASCII
    t = ''.join(KATA.get(ch, ch) for ch in t)            # katakana -> hiragana
    t = t.translate({ord(a): ord(b) for a, b in zip('０１２３４５６７８９', '0123456789')})
    return PUNCT.sub('', t)


def grams(t):
    return {t[i:i + 2] for i in range(len(t) - 1)} or ({t} if t else set())


def load_script():
    seqs = []
    for fn in sorted(glob.glob(os.path.join(ROOT, 'script', '*.json'))):
        try:
            d = json.load(open(fn, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(d, list):
            continue
        rows = [(os.path.basename(fn), e.get('off'), norm(e['jp']), e.get('en', '')) for e in d
                if isinstance(e, dict) and e.get('jp')]
        seqs.append(rows)
    return seqs


def build_index(seqs):
    wins = []
    for rows in seqs:
        for i in range(len(rows)):
            text = ''
            for w in range(4):
                if i + w >= len(rows):
                    break
                text += rows[i + w][2]
                wins.append((grams(text), rows[i]))
    inv = {}
    for k, (g, _) in enumerate(wins):
        for x in g:
            inv.setdefault(x, []).append(k)
    return wins, inv


def best(t, wins, inv):
    g = grams(norm(t))
    if not g:
        return 0.0, None
    hits = {}
    for x in g:
        for k in inv.get(x, ()):
            hits[k] = hits.get(k, 0) + 1
    if not hits:
        return 0.0, None
    k = max(hits, key=hits.get)
    return hits[k] / len(g), wins[k][1]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    wins, inv = build_index(load_script())
    out = {}
    for l in open(sys.argv[1], encoding='utf-8'):
        d = json.loads(l)
        segs = []
        for s in speech(d['segs']):
            sc, row = best(s['t'], wins, inv)
            segs.append(dict(s, score=round(sc, 2), where=row and [row[0], row[1]], en_hint=row and row[3][:80]))
        out[d['file']] = dict(dur=d['dur'], segs=segs)
    json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for f, d in out.items():
        if d['segs']:
            sc = [s['score'] for s in d['segs']]
            print(f"{f:14s} {len(sc):3d} segs, min {min(sc):.2f} mean {sum(sc)/len(sc):.2f}")
