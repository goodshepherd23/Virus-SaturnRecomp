"""Build the English Virus disc image.

  python tools/build.py <orig track1 .bin> <files dir> <script dir> <out dir>

English goes in script/ovNN.json "en". Markup in "en":
  {xx}   raw control code passed through verbatim (e.g. {m0420}{c1})
  \n     forced line break
  text   half-width ASCII, auto-wrapped to WRAP columns, two letters per glyph
Entries whose "en" has no leading "{" get the Japanese line's prefix codes
(m####, c1 speaker c7) rebuilt automatically, with the speaker taken from names.json.
"""
import json, os, re, struct, sys, collections

sys.path.insert(0, os.path.dirname(__file__))
import cdsector
import font6x12

BASE = 0x002A0000
WRAP = 40            # half-width columns per line (12 px glyph = 2 columns)
MAXLINES = 3
KANJI0 = 453         # FONT.DAT glyph index of 亜 (JIS 0x3021), confirmed in-game
NSLOTS = 2965        # JIS level-1 kanji


# ------------------------------------------------------------------ text
def sjis_of_slot(i):
    ku, ten = 16 + i // 94, 1 + i % 94
    j1, j2 = 0x20 + ku, 0x20 + ten
    s1 = (j1 + 1) // 2 + (0x70 if j1 <= 0x5E else 0xB0)
    s2 = j2 + (0x1F if j1 & 1 else 0x7E)
    if j1 & 1 and s2 >= 0x7F:
        s2 += 1
    return bytes([s1, s2])


# m#### box code, then optionally c1 <speaker> c<colour>. The speaker is Japanese text (non-ASCII, may hold
# furigana markers); the colour that closes it is usually c7 (speech) but can be c3 (a named thought).
PREFIX = re.compile(r'^(m\d{4})(?:c1((?:[^\x00-\x7f]|\}[12]?)+?)c(\d))?')


def parse_en(entry, names):
    """Return a list of ('code', str) / ('text', str) tokens for one entry."""
    en = entry['en']
    toks = []
    if not en.startswith('{m'):
        m = PREFIX.match(entry['jp'])
        if m:
            toks.append(('code', m.group(1)))
            if m.group(2) is not None and m.group(2) in names:
                toks += [('code', 'c1'), ('text', names[m.group(2)] + ' '), ('code', 'c' + m.group(3))]
            elif m.group(2) is not None and not en.startswith('{c'):
                raise SystemExit(f'unknown speaker {m.group(2)!r}: add it to names.json or '
                                 f'write the codes in "en": {entry["jp"][:40]}')
    for part in re.split(r'(\{[^}]*\})', en):
        if part.startswith('{'):
            toks.append(('code', part[1:-1]))
        elif part:
            toks.append(('text', part))
    return toks


def is_layout(entry):
    """True for menus, readouts and other hand-laid-out windows: keep their explicit {n} breaks.

    m#### is a screen position (cell XX, row YY). Boxes at cell 4 (m04YY: bottom m0420, top m0404, ...)
    are the normal dialogue windows and get re-flowed; small x0# codes there are just continuation
    indents. Anything else (other positions, or x## >= 10 inside the text) is a layout window."""
    jp = entry['jp']
    if not re.match(r'^q?(z\d\d)?m04\d\d', jp):
        return True
    return any(int(x) >= 10 for x in re.findall(r'x(\d\d)', jp))


def layout_lines(toks):
    """Split tokens into lines on n codes / newlines; return the text of each line."""
    lines = ['']
    for kind, s in toks:
        if kind == 'code':
            if s == 'n':
                lines.append('')
            continue
        parts = s.split('\n')
        lines[-1] += parts[0]
        for p in parts[1:]:
            lines.append(p)
    return lines


def wrap(toks, speaker_cols, flow=True):
    """Insert newline codes so each line is <= WRAP half-width columns."""
    if not flow:
        out = []
        for kind, s in toks:
            if kind == 'code':
                out.append((kind, s)); continue
            for k, part in enumerate(s.split('\n')):
                if k:
                    out.append(('code', 'n'))
                if part:
                    out.append(('text', part))
        return out, sum(1 for k, s in out if k == 'code' and s == 'n') + 1
    out, col, lines = [], speaker_cols, 1
    for kind, s in toks:
        if kind == 'code':
            if re.fullmatch(r'x0\d', s):    # continuation indent in a dialogue box: re-flow decides
                continue
            out.append((kind, s))
            if s == 'n':          # explicit {n}: a hard break
                col, lines = 0, lines + 1
            continue
        # Manual breaks are only hints: everything is re-flowed to WRAP.
        # Use {n} for a break that must stay.
        paras = [re.sub(r' *\n *', ' ', s)]
        for pi, para in enumerate(paras):
            lead = len(para) - len(para.lstrip(' '))
            if col == 0 and lead:
                out.append(('text', '  ')); col = 2
            para = para.lstrip(' ') if lead else para
            words = para.split(' ')
            buf = ''
            for wi, w in enumerate(words):
                piece = (' ' if wi and buf else ('' if not wi else ' ')) + w
                if col + len(buf) + len(piece) > WRAP and (buf or col > 2):
                    out.append(('text', buf)); out.append(('code', 'n'))
                    lines += 1; out.append(('text', '  ')); col = 2; buf = w
                else:
                    buf += piece
            if buf:
                out.append(('text', buf)); col += len(buf)
    return out, lines


# ------------------------------------------------------------------ tiles
class Tiles:
    def __init__(self):
        self.pairs = collections.Counter()

    @staticmethod
    def runs(toks):
        """Pair up letters per text run (each run padded to even length)."""
        for kind, s in toks:
            if kind == 'text':
                if len(s) % 2:
                    s += ' '
                for i in range(0, len(s), 2):
                    yield s[i:i + 2]

    def count(self, toks):
        self.pairs.update(self.runs(toks))

    def assign(self):
        ranked = [p for p, _ in self.pairs.most_common()]
        if len(ranked) > NSLOTS:
            raise SystemExit(f'{len(ranked)} letter pairs > {NSLOTS} glyph slots')
        self.slot = {p: i for i, p in enumerate(ranked)}
        return ranked

    def encode(self, toks):
        b = bytearray()
        for kind, s in toks:
            if kind == 'code':
                b += s.encode('ascii')
            else:
                if len(s) % 2:
                    s += ' '
                for i in range(0, len(s), 2):
                    b += sjis_of_slot(self.slot[s[i:i + 2]])
        return bytes(b)


def build_font(src_font, ranked):
    """Draw each letter pair into a kanji glyph: the game shows only the top-left 12x12 of each
    16x16 cell, so the left letter goes in columns 0-5 and the right one in columns 6-11.
    Letters come from tools/font6x12.py, an original font drawn for this project."""
    out = bytearray(src_font)
    for i, pair in enumerate(ranked):
        rows = [0] * 16
        for half, ch in enumerate(pair):
            for y, bits in enumerate(font6x12.glyph_rows(ch)):
                rows[y] |= bits << (10 if half == 0 else 4)
        o = (KANJI0 + i) * 32
        out[o:o + 32] = b''.join(r.to_bytes(2, 'big') for r in rows)
    return bytes(out)


# ------------------------------------------------------------------ overlays
def bss_end(ov, base=BASE):
    """End of the overlay's variables: code addresses just past the image (within 2 KB)."""
    end = base + len(ov)
    near = [p for i in range(0, len(ov) - 3, 2)
            for p in [struct.unpack('>I', ov[i:i + 4])[0]] if end <= p < end + 0x800]
    return (max(near + [end]) + 0x40 + 0xF) & ~0xF


def ram_cap(ov):
    """Highest address an overlay image may reach.

    Most scenes run beside an S*PROG/AIS_PROG/POLMAP module loaded at 0x002D0000. Scene 1 is already
    larger than that and instead keeps work data at 0x002E0000+ (observed: 0x2D8000-0x2FFFFF all zero).
    """
    return 0x002D0000 if BASE + len(ov) <= 0x002D0000 else 0x002E0000


def rebuild_overlay(ov, entries, enc, base=BASE, cap=None):
    """Write translated strings back, packing them as tightly as possible.

    Every translated line's original slot joins one free pool (adjacent slots merge). Each distinct
    English string is stored once (identical lines share an address) and placed biggest-first,
    best-fit, into the pool. Only what does not fit is appended after the variable area.
    Strings stay 4-byte aligned like the originals.
    """
    orig_len = len(ov)
    ov = bytearray(ov)
    slots, users = [], {}
    for e, data in zip(entries, enc):
        if data is None:
            continue
        if e.get('fixed'):        # table entry: stays in its own slot, never pooled or moved
            if len(data) + 1 > e['len']:
                raise SystemExit(f'fixed string at {e["off"]:#x} needs {len(data) + 1} bytes, slot is '
                                 f'{e["len"]}: {e["en"]!r}')
            ov[e['off']:e['off'] + e['len']] = (data + b'\0').ljust(e['len'], b'\0')
            continue
        slots.append((e['off'], e['off'] + e['len']))
        ov[e['off']:e['off'] + e['len']] = b'\0' * e['len']
        users.setdefault(data + b'\0', []).append(e)
    slots.sort()
    free = []
    for a, b in slots:
        a = (a + 3) & ~3
        if free and a <= free[-1][1]:
            free[-1] = (free[-1][0], max(free[-1][1], b))
        elif b > a:
            free.append((a, b))
    free = [(a, b - a) for a, b in free]
    gap_start = bss_end(bytes(ov[:orig_len]), base) - base
    tail = bytearray()
    moved = 0
    for data in sorted(users, key=len, reverse=True):
        need = (len(data) + 3) & ~3
        fits = [f for f in free if f[1] >= need]
        if fits:
            f = min(fits, key=lambda f: f[1])
            free.remove(f)
            off = f[0]
            if f[1] - need >= 4:
                free.append((off + need, f[1] - need))
        else:
            off = gap_start + len(tail)
            tail += b'\0' * need
            moved += len(users[data])
        if off < len(ov):
            ov[off:off + len(data)] = data
        else:
            tail[off - gap_start:off - gap_start + len(data)] = data
        for e in users[data]:
            for r in e['refs']:
                ov[r:r + 4] = struct.pack('>I', base + off)
    if tail:
        ov += b'\0' * (gap_start - len(ov)) + tail
    limit = ram_cap(bytes(ov[:orig_len])) if cap is None else cap
    return bytes(ov), moved, limit - (base + len(ov))


# Text outside VIRUS.BIN: (ISO name, load address, highest address it may reach or None = original size).
# DICTIO (0x280000) can grow up to TESHMES (0x293000); TESHMES up to the scene overlays (0x2A0000).
# Modules at 0x2D0000 (S*PROG, AIS_PROG, SUBXPROG, S18BPROG, POLMAP) share one slot that ends where POLMAP2
# loads (0x2DC000): no module or scene references anything in 0x2D8000-0x2DBFFF. POLMAP2 may reach 0x2E0000.
# 1ST_READ must fit its original size: what follows it in high work RAM is unknown.
MODULE_END = 0x002DC000
EXTRA_FILES = [('1ST_READ.PRG', 0x06004000, None), ('DICTIO.BIN', 0x00280000, 0x00293000),
               ('TESHMES.BIN', 0x00293000, 0x002A0000), ('POLMAP.BIN', 0x002D0000, MODULE_END),
               ('POLMAP2.BIN', 0x002DC000, 0x002E0000), ('AIS_PROG.BIN', 0x002D0000, MODULE_END),
               ('SUBXPROG.BIN', 0x002D0000, MODULE_END), ('S18BPROG.BIN', 0x002D0000, MODULE_END),
               ('ITEMDATA.BIN', 0, None)] + \
              [(f'S{n}PROG.BIN', 0x002D0000, MODULE_END) for n in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 16, 17, 18, 19, 23, 24)]


def main(track1, files, script, out, image_name='Virus (English)'):
    names = json.load(open(os.path.join(script, 'names.json'), encoding='utf-8'))
    vb = open(os.path.join(files, 'VIRUS.BIN'), 'rb').read()
    idx = open(os.path.join(files, 'VIRUS.IDX'), 'rb').read()
    ents = [struct.unpack('>II', idx[i:i + 8]) for i in range(0, len(idx), 8)]
    scripts = [json.load(open(os.path.join(script, f'ov{k:02d}.json'), encoding='utf-8'))
               for k in range(len(ents))]

    extras = []                    # (iso name, file bytes, entries, base, cap)
    for name, base, cap in EXTRA_FILES:
        jp = os.path.join(script, 'x_' + name.replace('.', '_') + '.json')
        if os.path.exists(jp):
            data = open(os.path.join(files, name), 'rb').read()
            extras.append((name, data, json.load(open(jp, encoding='utf-8')), base,
                           cap if cap is not None else base + len(data)))

    tiles = Tiles(); overflow = []

    def tokenize(sc, label):
        row = []
        for e in sc:
            # Lines with no kana/kanji (full-width Latin banners, digits, symbols) use glyphs the
            # font swap leaves alone, so the original already reads correctly: keep it.
            if not e.get('en') or not re.search('[぀-ヿ一-鿿]', e['jp']):
                row.append(None); continue
            toks, lines = wrap(parse_en(e, names), 0, flow=not is_layout(e))
            if lines > max(MAXLINES, e['jp'].count('n') + 1):
                overflow.append((label, e['off'], lines, e['en'][:60]))
            tiles.count(toks); row.append(toks)
        return row

    toks_all = [tokenize(sc, f'ov{k:02d}') for k, sc in enumerate(scripts)]
    toks_x = [tokenize(x[2], x[0]) for x in extras]
    ranked = tiles.assign()
    print(f'{len(ranked)} letter-pair glyphs used of {NSLOTS}')

    new_vb = bytearray(); new_idx = bytearray(); total_moved = 0; over = []; tight = []
    for k, ((sec, size), sc) in enumerate(zip(ents, scripts)):
        ov = vb[sec * 2048:sec * 2048 + size]
        enc = [tiles.encode(t) if t else None for t in toks_all[k]]
        ov, moved, headroom = rebuild_overlay(ov, sc, enc)
        total_moved += moved
        if headroom < 0:
            over.append((k, -headroom))
        elif headroom < 2048:
            tight.append((k, headroom))
        new_idx += struct.pack('>II', len(new_vb) // 2048, len(ov))
        new_vb += ov + b'\0' * (-len(ov) % 2048)
    print(f'strings relocated: {total_moved}')
    if tight:
        print('scenes with under 2 KB of RAM headroom:', ', '.join(f'ov{k:02d} ({h} B)' for k, h in tight))
    patched = {}
    for (name, data, sc, base, cap), row in zip(extras, toks_x):
        enc = [tiles.encode(t) if t else None for t in row]
        if sc and sc[0].get('fixed'):
            buf = bytearray(data)
            for e, b in zip(sc, enc):
                if b is None or e.get('seq'):
                    continue
                if len(b) > e['len'] - 1:
                    over.append((name, len(b) - (e['len'] - 1)))
                    continue
                buf[e['off']:e['off'] + e['len']] = b.ljust(e['len'], b'\0')
            # ITEMDATA descriptions: NUL-terminated strings back to back, found by counting, so
            # they are repacked in order into the same area (original bytes for untranslated ones).
            seq = [(e, b) for e, b in zip(sc, enc) if e.get('seq')]
            if seq:
                start = seq[0][0]['off']
                area = b''.join((b if b is not None else data[e['off']:e['off'] + e['len'] - 1]) + b'\0'
                                for e, b in seq)
                if len(area) > len(data) - start:
                    over.append((name + ' descriptions', len(area) - (len(data) - start)))
                else:
                    buf[start:] = area.ljust(len(data) - start, b'\0')
            patched['/' + name] = bytes(buf)
            continue
        new, moved, headroom = rebuild_overlay(data, sc, enc, base, cap)
        if headroom < 0:
            over.append((name, -headroom))
        patched['/' + name] = new
    if over:
        raise SystemExit('too big for RAM / field (shorten the English by this many bytes): '
                         + ', '.join(f'{k if isinstance(k, str) else "ov%02d" % k} +{b} B' for k, b in over))
    if overflow:
        print(f'WARNING: {len(overflow)} boxes over {MAXLINES} lines, e.g.', overflow[:3])
        for o in overflow: print('  long:', o)

    # Chapter title cards, pre-built by tools/cards.py into work/cards (needs Pillow, so run separately).
    cards_dir = os.path.join(os.path.dirname(os.path.abspath(files)), 'cards')
    if os.path.isdir(cards_dir):
        for name in sorted(os.listdir(cards_dir)):
            if name.upper().startswith('SKANS') and name.upper().endswith('.BIN'):
                patched['/' + name.upper()] = open(os.path.join(cards_dir, name), 'rb').read()
        print('title cards:', ', '.join(n for n in patched if n.startswith('/SKANS')))

    font = build_font(open(os.path.join(files, 'FONT.DAT'), 'rb').read(), ranked)
    os.makedirs(out, exist_ok=True)
    cdsector.patch_image(track1, os.path.join(out, image_name + ' (Track 1).bin'),
                         {'/FONT.DAT': font, '/VIRUS.IDX': bytes(new_idx), '/VIRUS.BIN': bytes(new_vb),
                          **patched})


if __name__ == '__main__':
    main(*sys.argv[1:5])
