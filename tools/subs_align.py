"""align.py movies.jsonl out.json [names...]  (run from the repo root; game files in work/files, script/ from dump_script.py) : monotonic alignment of speech segments to a scene's hidden boxes,
then cues (ms, ms, English with '|' breaks). Unmatched speech is listed as todo for hand translation."""
import json, os, re, sys, textwrap
sys.path.insert(0, 'tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_match import norm, grams
from subs_view import speech
import subs_draft as B
sys.stdout.reconfigure(encoding='utf-8')
ents = B.ents
from subs_view import HALLU

def speech2(segs):
    """subs_view.speech, plus segments Whisper rated as likely non-speech that still match a box well
    (S025_1, S496_1 and S453_1 lost whole conversations to the plain p < 0.6 rule)."""
    out = []
    for s in segs:
        if HALLU.match(s['t']): continue
        if s['p'] < 0.6: out.append(s); continue
        v, k = B.score(s['t'])
        if v >= 0.7 and len(s['t']) >= 4: out.append(s)
    return out

def region(segs):
    sc = [B.score(s['t']) for s in segs]
    anchors = [k for v, k in sc if k is not None and v >= 0.75 and not ents[k]['shown']]
    if not anchors: anchors = [k for v, k in sc if k is not None and v >= 0.5 and not ents[k]['shown']]
    if not anchors: return None
    ov = max(set(ents[k]['ov'] for k in anchors), key=lambda o: sum(ents[k]['ov'] == o for k in anchors))
    idx = sorted(ents[k]['i'] for k in anchors if ents[k]['ov'] == ov)
    groups = [[idx[0]]]
    for x in idx[1:]:
        if x - groups[-1][-1] <= 20: groups[-1].append(x)
        else: groups.append([x])
    g = max(groups, key=len)
    lo, hi = g[0] - 4, g[-1] + 4
    ks = [k for k, e in enumerate(ents) if e['ov'] == ov and lo <= e['i'] <= hi and e['jp'].startswith('m') and '注釈' not in e['jp']]
    return sorted(ks, key=lambda k: -ents[k]['i'])      # time order = descending index

def align(segs, boxes):
    G = [grams(norm(s['t'])) for s in segs]; BG = [ents[k]['g'] for k in boxes]
    n, m = len(segs), len(boxes); NEG = -1e9
    def run_score(i, a, b):
        g = G[i]
        if not g: return 0.0
        u = set().union(*BG[a:b+1]); hit = sum(1 for x in g if x in u)
        for c in range(a, b + 1):       # every box in a run must add something of its own
            others = set().union(*(BG[d] for d in range(a, b + 1) if d != c)) if b > a else set()
            if sum(1 for x in g if x in BG[c] and x not in others) < 2: return -1
        return hit / len(g)
    # dp[i][j]: best score with segments < i done, current box position j (next segment may use box >= j)
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]; bk = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    for i in range(n):
        for j in range(m + 1):
            if dp[i][j] == NEG: continue
            if dp[i][j] > dp[i+1][j]: dp[i+1][j] = dp[i][j]; bk[i+1][j] = (j, None)       # unassigned
            for a in range(j, m):
                for b in range(a, min(a + 3, m)):
                    v = run_score(i, a, b)
                    if v < 0.45: continue
                    s = dp[i][j] + v - 0.01 * (a - j)
                    if s > dp[i+1][b]: dp[i+1][b] = s; bk[i+1][b] = (j, (a, b))
    j = max(range(m + 1), key=lambda j: dp[n][j]); res = [None] * n
    for i in range(n, 0, -1):
        pj, run = bk[i][j]; res[i-1] = run; j = pj
    return res

def clean(t):
    t = B.clean(t)
    t = t.replace('"', '').replace('(', '').replace(')', '')
    return re.sub(r'\s+', ' ', t).strip()

def split_text(t, w=44, maxl=3):
    lines = textwrap.wrap(t, w)
    if len(lines) <= maxl: return ['|'.join(lines)]
    parts = re.split(r'(?<=[.!?…])\s+', t); out = []; cur = ''
    for p in parts:
        if cur and len(textwrap.wrap(cur + ' ' + p, w)) > 2: out.append(cur); cur = p
        else: cur = (cur + ' ' + p).strip()
    if cur: out.append(cur)
    return ['|'.join(textwrap.wrap(x, w)) for x in out]

def cues(segs, boxes, res):
    spans = {}
    for s, r in zip(segs, res):
        if r is None: continue
        a, b = r; ks = list(range(a, b + 1))
        L = [max(1, len(norm(ents[boxes[c]]['jp']))) for c in ks]; t0 = s['s']; tot = sum(L)
        for c, l in zip(ks, L):
            t1 = t0 + (s['e'] - s['s']) * l / tot
            sp = spans.setdefault(c, [t0, t1]); sp[0] = min(sp[0], t0); sp[1] = max(sp[1], t1); t0 = t1
    out = []
    for c in sorted(spans):
        s, e = spans[c]; txt = clean(ents[boxes[c]]['en'])
        if not txt: continue
        parts = split_text(txt); L = [len(p) for p in parts]; t0 = s
        for p, l in zip(parts, L):
            t1 = t0 + (e - s) * l / sum(L); out.append([t0, t1, p, f"ov{ents[boxes[c]]['ov']:02d}:{ents[boxes[c]]['i']}"]); t0 = t1
    return out

def finish(cs):
    """start -0.1 s, end +0.5 s, at least 1.5 s, stop 0.15 s before the next (NOTES.md rules)."""
    cs = sorted(cs); r = []
    for k, (s, e, t, *src) in enumerate(cs):
        s = max(0, s - 0.1); e = max(e + 0.5, s + 1.5)
        if k + 1 < len(cs): e = min(e, cs[k+1][0] - 0.1 - 0.15)
        r.append([int(round(s * 1000)), int(round(e * 1000)), t] + src)
    return r

if __name__ == '__main__':
    want = set(sys.argv[3:]); out = {}
    for l in open(sys.argv[1], encoding='utf-8'):
        d = json.loads(l)
        if want and d['file'] not in want: continue
        sp = speech2(d['segs'])
        if not sp: continue
        boxes = region(sp)
        if not boxes:
            out[d['file']] = dict(dur=d['dur'], cues=[], todo=[[s['s'], s['e'], s['t']] for s in sp]); continue
        res = align(sp, boxes)
        out[d['file']] = dict(dur=d['dur'], cues=finish(cues(sp, boxes, res)),
                              todo=[[s['s'], s['e'], s['t']] for s, r in zip(sp, res) if r is None])
    json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for f, v in out.items():
        print(f'== {f} {v["dur"]}s  cues {len(v["cues"])}  todo {len(v["todo"])}')
        if len(sys.argv) > 2 and want:
            for c in v['cues']: print(f'   {c[0]/1000:6.1f}-{c[1]/1000:6.1f} {c[3]:10s} {c[2]}')
            for t in v['todo']: print(f'   TODO {t[0]:6.1f}-{t[1]:6.1f} {t[2]}')
