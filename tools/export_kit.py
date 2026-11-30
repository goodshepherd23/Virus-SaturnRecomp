"""Export the translation into kit/patch/ for distribution.

  py -3.14 tools/export_kit.py

Ships only this project's own work:
  english.json  {script id: [[offset, crc32 of the Japanese line, English], ...]}  (no Japanese text)
  names.json    speaker name table keyed by crc32 of the Japanese name -> English
  cards.json    new "Infec"/"tion" glyph pixels + line-1 sprite positions for each title card
  source.json   SHA-1 of the original files the patch expects (to refuse the wrong disc)
plus the stdlib-only Python tools that rebuild the English disc from the player's own disc.
"""
import base64, glob, hashlib, json, os, shutil, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import lzss, skans

OUT = os.path.join(ROOT, 'kit', 'patch')
TOOLS = ['build.py', 'cdsector.py', 'font6x12.py', 'lzss.py', 'skans.py', 'dump_script.py',
         'dump_extra.py', 'scriptpath.py']


def wrap_sub(en, width=44):
    """Subtitle lines: keep '|' breaks, wrap anything longer than width (the runtime draws lines as given)."""
    import textwrap
    parts = en.split('|')
    if all(len(p) <= width for p in parts):
        return en
    return '|'.join(textwrap.wrap(' '.join(p.strip() for p in parts), width))


def crc(s):
    return zlib.crc32(s.encode('utf-8')) & 0xFFFFFFFF


def main():
    os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
    english = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'script', 'ov*.json')) + glob.glob(os.path.join(ROOT, 'script', 'x_*.json'))):
        sid = os.path.basename(p)[:-5]
        rows = [[e['off'], crc(e['jp']), e['en']] for e in json.load(open(p, encoding='utf-8')) if e['en']]
        english[sid] = rows
    json.dump(english, open(os.path.join(OUT, 'english.json'), 'w', encoding='utf-8'), ensure_ascii=True,
              separators=(',', ':'))
    names = json.load(open(os.path.join(ROOT, 'script', 'names.json'), encoding='utf-8'))
    json.dump({str(crc(k)): v for k, v in names.items()}, open(os.path.join(OUT, 'names.json'), 'w'), indent=0)

    cards = {}
    for k in range(1, 7):
        name = f'SKANS0{k}.BIN'
        d = open(os.path.join(ROOT, 'work', 'cards', name), 'rb').read()
        _, gl = skans.find_glyph_block(d)
        fr, _ = skans.parse_frames(d, skans.find_script(d))
        final = {e[0]: e for e in fr[-1][1]}
        cards[name] = {
            'glyphs': {str(g): [gl[g][0], gl[g][1], base64.b64encode(gl[g][2]).decode()] for g in (0, 1)},
            'entries': {str(g): list(final[g][1:]) for g in range(5)},
        }
    json.dump(cards, open(os.path.join(OUT, 'cards.json'), 'w'), separators=(',', ':'))

    # subtitles for spoken movies and voice clips: English only (script/subtitles.json holds the Japanese too)
    subs_src = os.path.join(ROOT, 'script', 'subtitles.json')
    nsubs = 0
    if os.path.isfile(subs_src):
        src_subs = json.load(open(subs_src, encoding='utf-8'))
        def cues_of(cues):
            return [[c['s'], c['e'], wrap_sub(c['en'])] for c in cues if c.get('en')]
        # movies are matched on the disc by content (size + SHA-1): names repeat across discs.
        # Keys are disc 1 names (work/av/NAME) or dN_NAME for discs 2 and 3 (work/av23/dN_NAME).
        movies = []
        for k, cues in sorted(src_subs.get('movies', {}).items()):
            cs = cues_of(cues)
            if not cs:
                continue
            p = os.path.join(ROOT, 'work', 'av23' if k[:3] in ('d2_', 'd3_') else 'av', k)
            data = open(p, 'rb').read()
            movies.append({'name': k[3:] if k[:3] in ('d2_', 'd3_') else k, 'size': len(data),
                           'sha1': hashlib.sha1(data).hexdigest(), 'cues': cs})
        voices = {k: cues_of(v) for k, v in src_subs.get('voices', {}).items()}
        kit_subs = {'movies': movies, 'voices': {k: v for k, v in voices.items() if v},
                    'swaps': src_subs.get('swaps', {})}
        nsubs = sum(len(m['cues']) for m in movies) + sum(len(v) for v in kit_subs['voices'].values())
        json.dump(kit_subs, open(os.path.join(OUT, 'subtitles.json'), 'w', encoding='utf-8'), ensure_ascii=True,
                  separators=(',', ':'))
    files = os.path.join(ROOT, 'work', 'files')
    needed = ['VIRUS.BIN', 'VIRUS.IDX', 'FONT.DAT', '1ST_READ.PRG', 'ITEMDATA.BIN', 'DICTIO.BIN', 'TESHMES.BIN', 'ADPCM.IDX'] + \
             [f'SKANS0{k}.BIN' for k in range(1, 7)]
    src = {n: hashlib.sha1(open(os.path.join(files, n), 'rb').read()).hexdigest() for n in needed}
    json.dump(src, open(os.path.join(OUT, 'source.json'), 'w'), indent=1)

    for t in TOOLS:
        shutil.copy(os.path.join(ROOT, 'tools', t), os.path.join(OUT, 'tools', t))
    n = sum(len(v) for v in english.values())
    print(f'kit/patch: {n} English lines in {len(english)} files, {len(cards)} title cards, '
          f'{nsubs} subtitle lines, {len(TOOLS)} tools')


if __name__ == '__main__':
    main()
