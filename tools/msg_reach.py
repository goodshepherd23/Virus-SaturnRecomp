"""reach.py : per overlay, which script boxes are passed to the message call (msg(n) shows entry n+1)."""
import json, struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh_calls import load, calls
MSG = 0x2cecd4
def table_start(ov, sc):
    """Start of the pointer run that holds the most box references (the message table)."""
    L = lambda i: struct.unpack('>I', ov[i:i+4])[0]
    ok = lambda i: 0x2A0000 <= L(i) < 0x2A0000 + len(ov)
    refs = {r for e in sc if isinstance(e, dict) and e.get('jp', '').startswith('m') for r in e.get('refs', [])}
    best = (0, 0)
    i = 0
    while i + 4 <= len(ov):
        if i % 4 == 0 and ok(i):
            j = i
            while j + 4 <= len(ov) and ok(j): j += 4
            k = sum(1 for r in refs if i <= r < j)
            if k > best[0]: best = (k, i)
            i = j
        else: i += 4 - i % 4 if i % 4 else 4
    return best[1]
def reach(n):
    ov = load(n); L = lambda i: struct.unpack('>I', ov[i:i+4])[0]
    sc = json.load(open(f'script/ov{n:02d}.json', encoding='utf-8'))
    tab = table_start(ov, sc)
    c = calls(ov)
    MSG = 0x2A0000 + ov.find(bytes.fromhex('e109e201c321'))
    ids = {r4 for _, t, r4, *_ in c if t == MSG and isinstance(r4, int)}
    unknown = sum(1 for _, t, r4, *_ in c if t == MSG and not isinstance(r4, int))
    status = {}
    for i, e in enumerate(sc):
        ent = [(r - tab) // 4 for r in e.get('refs', []) if r >= tab]
        status[i] = (ent, any(x - 1 in ids for x in ent))
    return status, unknown, len(ids)
if __name__ == '__main__':
    st, unk, nid = reach(int(sys.argv[1]))
    print('msg ids', nid, 'non-constant calls', unk, 'boxes', len(st), 'reached', sum(v[1] for v in st.values()))
    for i in map(int, sys.argv[2:]): print(i, st[i])
