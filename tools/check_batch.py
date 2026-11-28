"""Check a translation batch without applying it.

  python -X utf8 tools/check_batch.py <ov> <batch.tsv> [<start> <end>]

Reports: non-ASCII English, boxes over 3 lines, unknown speakers, control codes that differ from the
Japanese, indices outside the chunk, and TODO lines missing from the batch. Prints OK when clean.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
import build
from scriptpath import json_path

ov, batch = sys.argv[1], sys.argv[2]
e = json.load(open(json_path(ov), encoding='utf-8'))
names = json.load(open('script/names.json', encoding='utf-8'))
todo = None
if len(sys.argv) > 4:
    todo = set(json.load(open('script/chunks.json', encoding='utf-8'))[f'{ov}:{sys.argv[3]}:{sys.argv[4]}'])
CODE = re.compile(r'c\d|g\d\d|z\d\d|x\d\d|a\d\d|b\d|G\d\d|qz\d\d|\|')
problems, seen = [], set()


def jp_codes(jp, manual):
    if manual:                     # English writes its own {m####}...: compare every code after m####
        jp = re.sub(r'^m\d{4}', '', jp)
    else:                          # drop m#### and the c1 speaker c# block (the builder adds both)
        m = build.PREFIX.match(jp)
        jp = jp[m.end():] if m else jp
    jp = re.sub(r'}1[^}]*}2[^}]*}', '', jp)
    jp = re.sub(r'[^\x21-\x7e]+', ' ', jp)
    return [c for c in CODE.findall(jp) if c != 'c7']


for n, ln in enumerate(open(batch, encoding='utf-8'), 1):
    ln = ln.rstrip('\n')
    if not ln.strip() or ln.startswith('#'):
        continue
    cols = ln.split('\t')
    if len(cols) < 2 or not cols[0].strip().isdigit():
        problems.append(f'line {n}: not "<index>TAB<English>"'); continue
    i, en = int(cols[0]), cols[1].replace('\\n', '\n')
    seen.add(i)
    if i >= len(e):
        problems.append(f'{i}: no such entry'); continue
    if todo is not None and i not in todo:
        problems.append(f'{i}: not a TODO line of this chunk')
    bad = sorted({c for c in en if not (' ' <= c <= '~' or c == '\n')})
    if bad:
        problems.append(f'{i}: non-ASCII characters {bad}')
        continue
    ent = dict(e[i], en=en)
    try:
        toks = build.parse_en(ent, names)
    except SystemExit as ex:
        problems.append(f'{i}: {ex}'); continue
    layout = build.is_layout(e[i])
    wrapped, lines = build.wrap(toks, 0, flow=not layout)
    if layout:
        jp_lines = re.sub(r'}1([^}]*)}2[^}]*}', r'\1', e[i]['jp']).split('n')
        en_lines = build.layout_lines(toks)
        for li, t in enumerate(en_lines):
            if li < len(jp_lines):
                xm = re.search(r'x(\d\d)', jp_lines[li])
                jp_room = 2 * len(re.sub(r'[!-~]', '', jp_lines[li])) + 2
                if xm and int(xm.group(1)) >= 20:      # menu column far right: stay near the Japanese width
                    room = max(jp_room, 12)
                else:                                  # left-anchored text: rest of the 40-column window
                    # at least what the Japanese line proves fits (some windows are wider than 40)
                    room = max(build.WRAP - (2 * int(xm.group(1)) if xm else 0), jp_room)
                if len(t) > room:
                    problems.append(f'{i}: layout line {li + 1} is {len(t)} columns, the Japanese line has room '
                                    f'for about {room}: {t!r}')
        lines = max(lines, 1)
    if e[i].get('fixed'):
        nbytes = sum(len(s) if k == 'code' else (len(s) + 1) // 2 * 2 for k, s in wrapped)
        if nbytes > e[i]['len'] - 1:
            problems.append(f'{i}: fixed field holds {e[i]["len"] - 1} bytes, this needs {nbytes}: '
                            f'shorten to about {e[i]["len"] - 1 - (nbytes - len(en))} letters: {en!r}')
    maxl = max(build.MAXLINES, e[i]['jp'].count('n') + 1)   # menus/readouts may already use more lines
    if lines > maxl:
        problems.append(f'{i}: {lines} lines (max {maxl}), shorten: {en[:50]!r}')
    en_codes = [c for c in CODE.findall(' '.join(re.findall(r'\{([^}]*)\}', en))) if c != 'c7']
    want = jp_codes(e[i]['jp'], en.startswith('{m'))
    skip = {'c1'} if layout else {'c1'} | {f'x0{d}' for d in range(10)}   # x0# = indents, re-flowed
    if [c for c in en_codes if c not in skip] != [c for c in want if c not in skip]:
        problems.append(f'{i}: codes {en_codes} differ from Japanese {want}')
if todo is not None:
    missing = sorted(todo - seen)
    if missing:
        problems.append(f'missing TODO lines: {missing}')
print('\n'.join(problems) if problems else 'OK')
