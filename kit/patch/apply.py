"""Make an English Virus disc from the player's own Japanese disc 1, 2 or 3 (T-14304G).

  python apply.py "<Virus (Japan) (Disc N).cue>" <output folder>

Disc 1 becomes "Virus (English).cue" (with subtitles.txt); discs 2 and 3 become
"Virus (English) (Disc N).cue" (with "Virus (English) (Disc N).subtitles.txt"). All three discs hold the same
script files, so the same English goes into each.

Uses only the Python standard library. Reads the Japanese text, code and art from the player's disc and
combines them with this kit's English (english.json, cards.json) and its own 6x12 font. Nothing from the
game is stored in the kit.
"""
import base64, hashlib, json, os, re, shutil, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import build, dump_extra, dump_script, lzss, skans

SS = 2352


def say(msg):
    print(msg, flush=True)


def fail(msg):
    print('ERROR: ' + msg, file=sys.stderr, flush=True)
    sys.exit(1)


def read_cue(cue):
    files = re.findall(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY', open(cue, encoding='utf-8', errors='replace').read(),
                       re.M | re.I)
    files = [os.path.join(os.path.dirname(os.path.abspath(cue)), a or b) for a, b in files]
    if not files:
        fail(f'no FILE lines in {cue}')
    for f in files:
        if not os.path.isfile(f):
            fail(f'the cue sheet points at a missing file: {f}')
    return files


def iso_files(img):
    """Root directory of a MODE1/2352 image: {name: (lba, size)}."""
    def sec(n):
        img.seek(n * SS + 16)
        return img.read(2048)
    pvd = sec(16)
    lba, size = struct.unpack('<I', pvd[158:162])[0], struct.unpack('<I', pvd[166:170])[0]
    data = b''.join(sec(lba + i) for i in range((size + 2047) // 2048))
    out, i = {}, 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            i = (i // 2048 + 1) * 2048; continue
        name = data[i + 33:i + 33 + data[i + 32]].decode('latin1').split(';')[0]
        if name not in ('\0', '\1') and not data[i + 25] & 2:
            out[name] = (struct.unpack('<I', data[i + 2:i + 6])[0], struct.unpack('<I', data[i + 10:i + 14])[0])
        i += ln
    return out


def disc_number(track1):
    """1, 2 or 3 from the disc's IP.BIN ("CD-n/3"); fails on anything that is not Virus."""
    with open(track1, 'rb') as img:
        head = img.read(16 + 0x60)[16:]
    if not head.startswith(b'SEGA SEGASATURN'):
        fail('this is not a Sega Saturn disc image (track 1 must be MODE1/2352 .bin)')
    if head[0x20:0x28] != b'T-14304G':
        fail(f'this disc is {head[0x20:0x2A].decode("latin1").strip()}, not Virus (T-14304G)')
    m = re.search(rb'CD-([123])/3', head)
    if not m:
        fail('this disc of Virus does not say which disc it is (CD-n/3)')
    return int(m.group(1))


def extract(track1, dest):
    os.makedirs(dest, exist_ok=True)
    with open(track1, 'rb') as img:
        img.seek(0)
        head = img.read(16 + 0x60)[16:]
        if not head.startswith(b'SEGA SEGASATURN'):
            fail('this is not a Sega Saturn disc image (track 1 must be MODE1/2352 .bin)')
        if head[0x20:0x28] != b'T-14304G':
            fail(f'this disc is {head[0x20:0x2A].decode("latin1").strip()}, not Virus (T-14304G)')
        listing = iso_files(img)
        for name, (lba, size) in listing.items():
            if name.endswith('.AVI') or name in ('ADPCM.DAT', 'V_TONE.BIN'):
                continue
            buf = bytearray()
            for i in range((size + 2047) // 2048):
                img.seek((lba + i) * SS + 16); buf += img.read(2048)
            open(os.path.join(dest, name), 'wb').write(buf[:size])
    return listing


def write_subtitles(track1, files, dest, disc=1):
    """subtitles.txt for the runtime: sector runs of the spoken movies and voice clips, with English lines.
    Movies are found by content, not name: the three discs reuse names for different movies and carry some
    movies under other names. Each entry has the movie's size and SHA-1, which pick it out on any disc.
    "swaps" maps a voice clip to the disc it asks for: an S track, so the runtime changes discs on cue."""
    path = os.path.join(HERE, 'subtitles.json')
    if not os.path.isfile(path):
        return 0
    subs = json.load(open(path, encoding='utf-8'))
    with open(track1, 'rb') as img:
        listing = iso_files(img)
    idx = open(os.path.join(files, 'ADPCM.IDX'), 'rb').read()
    offs = struct.unpack('>%dI' % (len(idx) // 4), idx)
    base, size = listing['ADPCM.DAT']
    total = (size + 2047) // 2048
    n = 0
    with open(dest, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# Virus (English) subtitles for SaturnRecomp. Delete this file to turn subtitles off.\n')
        movies = subs.get('movies', [])
        sizes = {m['size'] for m in movies}
        by_sha = {m['sha1']: m for m in movies}
        with open(track1, 'rb') as img:
            for name, (lba, size) in sorted(listing.items()):
                if not name.endswith('.AVI') or size not in sizes:
                    continue
                h = hashlib.sha1()
                for i in range((size + 2047) // 2048):
                    img.seek((lba + i) * SS + 16)
                    h.update(img.read(2048) if (i + 1) * 2048 <= size else img.read(2048)[:size - i * 2048])
                m = by_sha.get(h.hexdigest())
                if not m:
                    continue
                f.write('@ %d %d M %s\n' % (lba, (size + 2047) // 2048, name))
                for a, b, t in m['cues']:
                    f.write('%d %d %s\n' % (a, b, t)); n += 1
        for k, cues in sorted(subs.get('voices', {}).items(), key=lambda kv: int(kv[0])):
            k = int(k)
            nxt = offs[k + 1] if k + 1 < len(offs) else total
            f.write('@ %d %d V voice%04d\n' % (base + offs[k], max(1, nxt - offs[k]), k))
            for a, b, t in cues:
                f.write('%d %d %s\n' % (a, b, t)); n += 1
        for k, (want, text) in sorted(subs.get('swaps', {}).items(), key=lambda kv: int(kv[0])):
            k = int(k)
            nxt = offs[k + 1] if k + 1 < len(offs) else total
            f.write('@ %d %d S %d swap%04d\n' % (base + offs[k], max(1, nxt - offs[k]), want, k))
            f.write('0 3500 %s\n' % text)
    return n


def splice_card(d, card):
    """Put the English "Infec"/"tion" glyphs and line-1 positions into one SKANS file."""
    gp, glyphs = skans.find_glyph_block(d)
    if gp is None:
        fail('a title card file is not in the expected format')
    gl = [list(g) for g in glyphs]
    for g, (w, h, px) in card['glyphs'].items():
        gl[int(g)] = [w, h, base64.b64decode(px)]
    # keep each glyph's original type word (letters are 0x0400; card 4 also holds 0x0420/0x0430 images)
    raw = struct.pack('>H', len(gl)) + b''.join(struct.pack('>HHH', t, w, h) + px
                                                for t, (w, h, px) in zip(card_types(d, gp), gl))
    payload = struct.pack('>I', 0x01000000 | len(raw)) + lzss.compress(raw)
    payload += b'\0' * (-len(payload) % 4)
    blocks, pos = [], 0
    while pos + 4 <= len(d):
        s = struct.unpack('>I', d[pos:pos + 4])[0]
        if s == 0 or pos + 4 + s > len(d):
            break
        blocks.append([pos, d[pos + 4:pos + 4 + s]]); pos += 4 + s
    trailer = d[pos:]
    gi = [b[0] for b in blocks].index(gp)
    blocks[gi][1] = payload
    d2 = bytearray(d)
    sp = skans.find_script(d)
    frames, _ = skans.parse_frames(d, sp)
    ent = {int(g): v for g, v in card['entries'].items()}
    for fpos, ents in frames:
        for k, (g, sz, x, y) in enumerate(ents):
            if g in ent:
                struct.pack_into('>HHHH', d2, fpos + 2 + 8 * k, g, *ent[g])
    si = max(i for i, b in enumerate(blocks) if b[0] <= sp)
    blocks[si][1] = bytes(d2[blocks[si][0] + 4:blocks[si][0] + 4 + len(blocks[si][1])])
    return b''.join(struct.pack('>I', len(p)) + p for _, p in blocks) + trailer


def card_types(d, gp):
    u = struct.unpack('>I', d[gp + 4:gp + 8])[0] & 0xFFFFFF
    out, _ = lzss.decompress(d, gp + 8, u)
    n, pos, types = struct.unpack('>H', out[:2])[0], 2, []
    for _ in range(n):
        t, w, h = struct.unpack('>HHH', out[pos:pos + 6]); types.append(t); pos += 6 + w * h
    return types


def main(cue, out):
    out = os.path.abspath(out)
    work = os.path.join(out, 'work')
    files, script, cards = os.path.join(work, 'files'), os.path.join(work, 'script'), os.path.join(work, 'cards')
    for d in (files, script, cards):
        os.makedirs(d, exist_ok=True)
    tracks = read_cue(cue)
    disc = disc_number(tracks[0])
    dname = 'Virus (English)' if disc == 1 else 'Virus (English) (Disc %d)' % disc
    say(f'Reading your disc {disc}...')
    extract(tracks[0], files)
    expected = json.load(open(os.path.join(HERE, 'source.json')))
    for name, sha in expected.items():
        got = hashlib.sha1(open(os.path.join(files, name), 'rb').read()).hexdigest()
        if got != sha:
            fail(f'{name} on your disc is not the version this kit was made for (a modified or different dump?)')
    say('Finding the script on your disc...')
    cwd = os.getcwd()
    os.chdir(work)                      # dump_* write to script/ relative paths given below
    try:
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            dump_script.main(files, script)
            dump_extra.main(files, script)
    finally:
        os.chdir(cwd)
    say('Adding the English...')
    english = json.load(open(os.path.join(HERE, 'english.json'), encoding='utf-8'))
    bad = 0
    for sid, rows in english.items():
        p = os.path.join(script, sid + '.json')
        ents = {e['off']: e for e in json.load(open(p, encoding='utf-8'))}
        for off, c, en in rows:
            e = ents.get(off)
            if e is None or zlib.crc32(e['jp'].encode('utf-8')) & 0xFFFFFFFF != c:
                bad += 1; continue
            e['en'] = en
        json.dump(list(ents.values()), open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    if bad:
        fail(f'{bad} lines did not match your disc; this kit needs Virus (Japan), T-14304G V1.001')
    # speaker names: the kit keys them by crc32; recover the Japanese keys from your disc's own script
    hashed = json.load(open(os.path.join(HERE, 'names.json'), encoding='utf-8'))
    names = {}
    for fn in os.listdir(script):
        if fn.endswith('.json') and fn != 'names.json':
            for e in json.load(open(os.path.join(script, fn), encoding='utf-8')):
                m = build.PREFIX.match(e['jp'])
                if m and m.group(2):
                    k = str(zlib.crc32(m.group(2).encode('utf-8')) & 0xFFFFFFFF)
                    if k in hashed:
                        names[m.group(2)] = hashed[k]
    json.dump(names, open(os.path.join(script, 'names.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    say('Translating the chapter title cards...')
    for name, card in json.load(open(os.path.join(HERE, 'cards.json'))).items():
        open(os.path.join(cards, name), 'wb').write(splice_card(open(os.path.join(files, name), 'rb').read(), card))
    say('Writing the English disc (a few minutes)...')
    build.main(tracks[0], files, script, out, dname)
    # audio tracks are copied as they are; the cue keeps the source's TRACK/INDEX lines
    lines, k = [], 0
    for ln in open(cue, encoding='utf-8', errors='replace').read().splitlines():
        if re.match(r'\s*FILE\s', ln, re.I):
            k += 1
            if k > 1:
                shutil.copyfile(tracks[k - 1], os.path.join(out, '%s (Track %d).bin' % (dname, k)))
            ln = 'FILE "%s (Track %d).bin" BINARY' % (dname, k)
        elif not re.match(r'\s*(TRACK|INDEX|PREGAP|POSTGAP)\s', ln, re.I):
            continue                    # CATALOG and the like
        lines.append(ln)
    with open(os.path.join(out, dname + '.cue'), 'w', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    subs = 'subtitles.txt' if disc == 1 else dname + '.subtitles.txt'
    n = write_subtitles(os.path.join(out, dname + ' (Track 1).bin'), files, os.path.join(out, subs), disc)
    if n:
        say(f'Subtitles: {n} lines for the spoken movies and voice clips.')
    shutil.rmtree(work, ignore_errors=True)
    say('Done.')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        fail('usage: apply.py <disc .cue> <output folder>')
    main(sys.argv[1], sys.argv[2])
