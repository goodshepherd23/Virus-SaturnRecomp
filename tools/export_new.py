"""Export untranslated script entries with nearby translated lines for context.

  export_new.py out.txt

Format per entry:  ### <file> <offset hex> [fixed <len>]   then JP, then neighbours as  ~ <en>.
Translations go in a TSV: <file>\t<offset hex>\t<English>  (see apply_new.py)."""
import json, glob, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = open(sys.argv[1], 'w', encoding='utf-8')
n = 0
for p in sorted(glob.glob(os.path.join(ROOT, 'script', 'ov*.json')) + glob.glob(os.path.join(ROOT, 'script', 'x_*.json'))):
    ents = json.load(open(p, encoding='utf-8'))
    fn = os.path.basename(p)
    for i, e in enumerate(ents):
        if e['en']:
            continue
        n += 1
        tag = f" fixed {e['len']}" if e.get('fixed') and not e['refs'] else ''
        out.write(f"### {fn} {e['off']:#x}{tag}\n{e['jp']}\n")
        for j in (i + 2, i + 1, i - 1, i - 2):            # reverse order: higher index plays first
            if 0 <= j < len(ents) and ents[j]['en'] and abs(ents[j]['off'] - e['off']) < 0x400:
                out.write(f"  ~{'+' if j > i else '-'} {ents[j]['en'][:110]}\n")
print(n, 'entries')
