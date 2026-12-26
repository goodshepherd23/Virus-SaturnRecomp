#!/usr/bin/env python3
"""Virus in English (SaturnRecomp) setup for Linux.

Wine and Proton have no working PowerShell, so setup.ps1 cannot run there. This
does the same job natively: it builds the Windows runtime on this PC from the
author's public source, with the runtime fixes applied, and makes the English
discs from YOUR discs with patch/apply.py. Virus.exe then runs it through
Proton. Nothing from SaturnRecomp, the BIOS or the game is shipped in this kit.

Needs an x86-64 PC, glibc 2.34 or newer (any distro since 2022) and Python 3.8 or
newer, nothing else: no root, no packages, no compiler. Everything it downloads is
pinned (by SHA-256, or by commit for the SaturnRecomp source, as in setup.ps1) and
goes in tools/ and build/ in the data folder.

Run by prepare-linux.sh. Prints "progress <0-1> <text>" lines, and on a file that
is wrong "wrong-input <disc|disc2|disc3|bios> <reason>", as RecompLauncher expects.
"""
import argparse
import concurrent.futures
import hashlib
import http.client
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile

SATURN_COMMIT = '26c9715e5493054b8a205aa31d73d8f125fdd8f5'
SATURN_URL = 'https://codeload.github.com/sonsegajp/SaturnRecomp/zip/' + SATURN_COMMIT
CHDR_URL = 'https://codeload.github.com/rtissera/libchdr/zip/'
# pl_mpeg (MIT, one header) decodes the cleaned-up movies inside the runtime.
PLMPEG_URL = 'https://raw.githubusercontent.com/phoboslab/pl_mpeg/c871f2be022ece7ef4f64230b4fb8e1fb9eb6023/pl_mpeg.h'
PLMPEG_SHA256 = '3a8cb30c83c2a1147719c30fe0c8b93da2987aa43140077c575b39aaa75fc2c9'

# name: (url, sha256, the folder inside the archive)
DOWNLOADS = {
    'gcc': ('https://github.com/xpack-dev-tools/mingw-w64-gcc-xpack/releases/download/v15.2.0-2/'
            'xpack-mingw-w64-gcc-15.2.0-2-linux-x64.tar.gz',
            'daf373cbea59bb04cc610cdc26ef98828eb5c5eee3407d448d3b26272fa816d5', 'xpack-mingw-w64-gcc-15.2.0-2'),
    'glslang': ('https://github.com/KhronosGroup/glslang/releases/download/16.7.0/'
                'glslang-16.7.0-linux-x86_64-release.tar.gz',
                'd0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c', None),
    'sdl2': ('https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-devel-2.32.10-mingw.tar.gz',
             '83a5d74012311edc3c0d40ea6faecbe57ad692aa033fa5dc273cc937e3938ff2', 'SDL2-2.32.10'),
    'vulkan': ('https://codeload.github.com/KhronosGroup/Vulkan-Headers/tar.gz/refs/tags/vulkan-sdk-1.4.363.0',
               '4a078be12bef21cfebc09d878b77a63cff9d68f899254a0b00d0e37ef73e7f7e', None),
    'zlib': ('https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz',
             '9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23', 'zlib-1.3.1'),
    'zstd': ('https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz',
             'eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3', 'zstd-1.5.7'),
}
# The hot loops, built with a speed profile (pgo-linux/, recorded with the compiler above playing the game).
PROFILED = ('sh2_interp', 'm68k', 'scsp', 'scsp_dsp')


class SetupError(Exception):
    pass


class WrongInput(SetupError):
    def __init__(self, which, reason):
        super().__init__(reason)
        self.which = which


def progress(p, text):
    print('progress %.2f %s' % (p, text), flush=True)


def say(text):
    print(text, flush=True)


# ---------------------------------------------------------------- downloads
def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def download(url, dest, digest=None):
    """Fetches url to dest, checked against digest when there is one."""
    part = dest + '.part'
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Virus-SaturnRecomp-setup'})
            with urllib.request.urlopen(req, timeout=60) as r, open(part, 'wb') as f:
                want = r.headers.get('Content-Length')
                shutil.copyfileobj(r, f, 1 << 20)
            if want and os.path.getsize(part) != int(want):
                raise OSError('the download stopped early')
            if digest and sha256(part) != digest:
                raise OSError('the download failed its checksum')
            os.replace(part, dest)
            return
        except (OSError, http.client.HTTPException) as e:   # URLError and timeouts are OSErrors
            if os.path.exists(part):
                os.remove(part)
            if attempt == 3:
                raise SetupError('Could not download %s: %s. Check your internet connection and try again.' % (url, e))
            time.sleep(2 * attempt)


def extract_tar(archive, to):
    with tarfile.open(archive) as t:
        if hasattr(tarfile, 'tar_filter'):
            t.extractall(to, filter='tar')
        else:
            t.extractall(to)


def fetch(name, tools):
    """The unpacked download, fetched once and kept in tools/."""
    url, digest, top = DOWNLOADS[name]
    home = os.path.join(tools, 'linux-' + name)
    mark = os.path.join(home, '.sha256')
    if not (os.path.isfile(mark) and open(mark).read() == digest):
        shutil.rmtree(home, ignore_errors=True)
        os.makedirs(home)
        archive = os.path.join(home, 'download')
        download(url, archive, digest)
        extract_tar(archive, home)
        os.remove(archive)
        with open(mark, 'w') as f:
            f.write(digest)
    if top is None:
        dirs = [d for d in os.listdir(home) if os.path.isdir(os.path.join(home, d))]
        top = dirs[0] if len(dirs) == 1 else ''
    return os.path.join(home, top)


# ---------------------------------------------------------------- patches
def apply_patch(tree, patch):
    """Applies a unified diff strictly: every hunk must match, at its line or nearby.
    A file with Windows line endings keeps them (the patches have Unix ones)."""
    with open(patch, 'rb') as f:
        lines = f.read().split(b'\n')
    i, name = 0, os.path.basename(patch)
    while i < len(lines):
        if not (lines[i].startswith(b'--- ') and i + 1 < len(lines) and lines[i + 1].startswith(b'+++ ')):
            i += 1
            continue
        old, new = (lines[i + k][4:].split(b'\t')[0].decode() for k in (0, 1))
        i += 2
        rel = (old if new == '/dev/null' else new).split('/', 1)[1]
        path = os.path.join(tree, rel)
        if old == '/dev/null':
            if os.path.exists(path):
                raise SetupError('Patch %s did not apply: %s already exists.' % (name, rel))
            text, crlf = [], False
        else:
            with open(path, 'rb') as f:
                body = f.read()
            crlf = b'\r\n' in body
            text = (body.replace(b'\r\n', b'\n') if crlf else body).split(b'\n')
        offset = 0
        while i < len(lines) and lines[i].startswith(b'@@ '):
            m = re.match(rb'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', lines[i])
            start, n_old, n_new = int(m.group(1)), int(m.group(2) or 1), int(m.group(4) or 1)
            i += 1
            before, after = [], []
            while len(before) < n_old or len(after) < n_new:
                tag, body = lines[i][:1], lines[i][1:]
                if tag in (b' ', b''):
                    before.append(body)
                    after.append(body)
                elif tag == b'-':
                    before.append(body)
                elif tag == b'+':
                    after.append(body)
                elif tag != b'\\':
                    raise SetupError('Patch %s is damaged.' % name)
                i += 1
            no_eol = i < len(lines) and lines[i].startswith(b'\\')
            if no_eol:
                i += 1
            at = (start - 1 if n_old else start) + offset
            for shift in sorted(range(-200, 201), key=abs):
                k = at + shift
                if k >= 0 and text[k:k + n_old] == before:
                    break
            else:
                raise SetupError('Patch %s did not apply to %s.' % (name, rel))
            text[k:k + n_old] = after
            offset += shift + n_new - n_old
            if old == '/dev/null' and not no_eol:
                text.append(b'')
        if new == '/dev/null':
            os.remove(path)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write((b'\r\n' if crlf else b'\n').join(text))


# ---------------------------------------------------------------- the player's files
def read_cue(path):
    """Cue sheets come as UTF-8 (with or without a byte-order mark), UTF-16 or an ANSI code page."""
    with open(path, 'rb') as f:
        b = f.read(1 << 20)
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return b.decode('utf-16', 'replace')
    try:
        return b.decode('utf-8-sig')
    except UnicodeDecodeError:
        return b.decode('cp1252', 'replace')


def beside(folder, name):
    """The file called name in folder, whatever its case (Wine ignores case too), or None."""
    name = name.replace('\\', '/')
    path = os.path.join(folder, name)
    if os.path.isfile(path):
        return path
    folder, name = os.path.split(path)
    try:
        for f in os.listdir(folder):
            if f.lower() == name.lower() and os.path.isfile(os.path.join(folder, f)):
                return os.path.join(folder, f)
    except OSError:
        pass
    return None


def check_disc(cue, n, build):
    """Checks that cue is disc n of Virus (Japan) and returns a copy of the sheet for patch/apply.py, with full
    paths: apply.py reads UTF-8 only, and Linux, unlike Windows, minds the case of file names."""
    which = 'disc' if n == 1 else 'disc%d' % n
    if not os.path.isfile(cue):
        raise WrongInput(which, 'The disc %d image is missing.' % n)
    if os.path.splitext(cue)[1].lower() != '.cue':
        raise WrongInput(which, 'Pick the .cue of Virus disc %d (CUE/BIN). The English disc is made from its raw '
                                'tracks, so .chd and .iso cannot be used.' % n)
    text = read_cue(cue)
    if not re.search(r'MODE1/2352', text, re.I):
        raise WrongInput(which, 'Track 1 must be a raw MODE1/2352 .bin (a Redump-style CUE/BIN).')
    lines, tracks = [], []
    for line in text.splitlines():
        m = re.match(r'\s*FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY\s*$', line, re.I)
        if m:
            name = m.group(1) or m.group(2)
            path = beside(os.path.dirname(cue), name)
            if not path:
                raise WrongInput(which, 'The cue sheet names a file that is not beside it: %s' % name)
            tracks.append(path)
            line = 'FILE "%s" BINARY' % path
        lines.append(line)
    if not tracks:
        raise WrongInput(which, 'No valid FILE lines in %s.' % os.path.basename(cue))
    with open(tracks[0], 'rb') as f:
        head = f.read(16 + 96)[16:]
    if not head.startswith(b'SEGA SEGASATURN'):
        raise WrongInput(which, 'This is not a Sega Saturn disc image.')
    if head[0x20:0x28] != b'T-14304G':
        raise WrongInput(which, 'This disc is %s, not Virus (T-14304G).' % head[0x20:0x2a].decode('ascii', 'replace').strip())
    if b'CD-%d/3' % n not in head:
        raise WrongInput(which, 'This is not disc %d of Virus.' % n)
    sheet = os.path.join(build, 'disc%d.cue' % n)
    with open(sheet, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return sheet


# ---------------------------------------------------------------- build
def step(p, text):   # building the runtime is the first part of setup
    progress(0.02 + 0.63 * p, text)


class Build:
    def __init__(self, data, kit):
        self.data, self.kit = data, kit
        self.tools = os.path.join(data, 'tools')
        self.work = os.path.join(data, 'build')
        self.src = os.path.join(self.work, 'SaturnRecomp')
        self.out = os.path.join(self.src, 'out')
        self.log = open(os.path.join(data, 'setup.log'), 'a', encoding='utf-8')

    def run(self, cmd, what):
        p = subprocess.run(cmd, cwd=self.src, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True, errors='replace')
        self.log.write('$ %s\n%s' % (' '.join(cmd), p.stdout))
        self.log.flush()
        if p.returncode:
            say(p.stdout[-1500:])
            raise SetupError('%s failed. The details are in %s' % (what, self.log.name))

    def source(self):
        step(0.35, 'Getting the SaturnRecomp source')
        shutil.rmtree(self.src, ignore_errors=True)
        archive = os.path.join(self.work, 'SaturnRecomp.zip')
        download(SATURN_URL, archive)
        try:
            with zipfile.ZipFile(archive) as z:
                z.extractall(self.work)
        except zipfile.BadZipFile:
            raise SetupError('The SaturnRecomp download is damaged. Try again.')
        os.remove(archive)
        os.rename(os.path.join(self.work, 'SaturnRecomp-' + SATURN_COMMIT), self.src)
        patches = os.path.join(self.kit, 'patches')
        for p in sorted(os.listdir(patches)):
            if p.endswith('.patch'):
                apply_patch(self.src, os.path.join(patches, p))

    def libchdr(self):
        """libchdr for .chd images. kit/libchdr.sha256 pins its commit and every file used."""
        with open(os.path.join(self.kit, 'libchdr.sha256'), encoding='utf-8') as f:
            lines = f.read().splitlines()
        commit = re.search(r'@ ([0-9a-f]{40})', lines[0]).group(1)
        files = [(l[:64], l[66:].replace('\\', '/')) for l in lines if re.match(r'[0-9a-f]{64}  ', l)]
        archive = os.path.join(self.work, 'libchdr.zip')
        download(CHDR_URL + commit, archive)
        to = os.path.join(self.src, 'external', 'libchdr')
        with zipfile.ZipFile(archive) as z:
            top = z.namelist()[0].split('/')[0]
            for digest, name in files:
                body = z.read('%s/%s' % (top, name))
                if hashlib.sha256(body).hexdigest() != digest:
                    raise SetupError('libchdr failed its checksum: ' + name)
                path = os.path.join(to, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'wb') as f:
                    f.write(body)
        os.remove(archive)

    def pl_mpeg(self):
        to = os.path.join(self.src, 'external', 'pl_mpeg', 'pl_mpeg.h')
        os.makedirs(os.path.dirname(to), exist_ok=True)
        download(PLMPEG_URL, to)
        with open(to, 'rb') as f:
            if hashlib.sha256(f.read()).hexdigest() != PLMPEG_SHA256:
                raise SetupError('pl_mpeg failed its checksum.')

    def build(self):
        step(0.05, 'Getting the compiler (the biggest download)')
        prefix = os.path.join(fetch('gcc', self.tools), 'bin', 'x86_64-w64-mingw32-')
        cc = prefix + 'gcc'
        step(0.28, 'Getting the libraries')
        glslang, sdl, vulkan, zlib, zstd = (fetch(n, self.tools) for n in ('glslang', 'sdl2', 'vulkan', 'zlib', 'zstd'))
        sdl = os.path.join(sdl, 'x86_64-w64-mingw32')
        self.source()
        self.libchdr()
        self.pl_mpeg()

        step(0.45, 'Compiling the shaders')
        shaders = os.path.join(self.src, 'runner', 'shaders')
        for s in ('vdp1.comp', 'vdp2.comp', 'postprocess.comp', 'game_overlay.vert', 'game_overlay.frag'):
            s = os.path.join(shaders, s)
            self.run([os.path.join(glslang, 'bin', 'glslang'), '-V', s, '-o', s + '.spv'], 'Compiling the shaders')

        # An import library for the system's vulkan-1.dll (Wine's own), made from the headers' function list.
        # Relative on purpose (gcc runs in self.src): gcc names private functions in the speed profile after the
        # object's path as given, so with a full path the profile would fit only the folder it was recorded in.
        obj = 'out/obj'
        os.makedirs(os.path.join(self.src, obj), exist_ok=True)
        with open(os.path.join(vulkan, 'include', 'vulkan', 'vulkan_core.h'), encoding='utf-8') as f:
            names = sorted(set(re.findall(r'VKAPI_CALL (vk\w+)\(', f.read())))
        with open(os.path.join(self.src, obj, 'vulkan-1.def'), 'w') as f:
            f.write('LIBRARY vulkan-1.dll\nEXPORTS\n' + '\n'.join(names) + '\n')
        self.run([prefix + 'dlltool', '-d', obj + '/vulkan-1.def', '-l', obj + '/libvulkan-1.a'], 'Making the Vulkan library')

        # The same sources and flags as tools/build_runtime.ps1, plus one. This GCC (15.2) can place 32-byte AVX
        # values on Windows' 16-byte aligned stack and then use instructions that crash there: changing any
        # setting in the game did (issue #16 of the Baroque kit). This makes the assembler write the unaligned forms instead.
        flags = ['-O3', '-march=native', '-mtune=native', '-std=c11', '-flto', '-Wa,-muse-unaligned-vector-move',
                 '-Irunner/include', '-Irecompiler/include', '-Iexternal/sh2-recomp-core/common', '-Iexternal/pl_mpeg',
                 '-DDISC_WITH_CHD', '-DCHDR_SYSTEM_ZLIB', '-DCHDR_SYSTEM_ZSTD', '-DWANT_RAW_DATA_SECTOR=1',
                 '-DWANT_SUBCODE=1', '-DVERIFY_BLOCK_CRC=1', '-Iexternal/libchdr/include',
                 '-Iexternal/libchdr/deps/lzma-26.02/include', '-I' + zlib, '-I' + os.path.join(zstd, 'lib'),
                 '-I' + os.path.join(sdl, 'include'), '-I' + os.path.join(sdl, 'include', 'SDL2'),
                 '-I' + os.path.join(vulkan, 'include')]
        sources = ['runner/src/%s.c' % n for n in (
            'bus scu_dsp sh2_interp bios cdblock vdp1 debugview vdp2 m68k m68k_bus scsp scsp_dsp sound png smpc '
            'window vulkan_renderer runtime_settings game_overlay game_overlay_vk movie_replace').split()]
        sources += ['recompiler/src/disc.c', 'recompiler/src/game_config.c', 'recompiler/src/disc_chd.c',
                    'external/sh2-recomp-core/common/sh2_decoder.c', 'external/libchdr/deps/lzma-26.02/src/LzmaDec.c']
        chd = os.path.join(self.src, 'external', 'libchdr', 'src')
        sources += ['external/libchdr/src/' + n for n in sorted(os.listdir(chd)) if n.endswith('.c')]
        lib = [os.path.join(zlib, n + '.c') for n in 'adler32 crc32 inffast inflate inftrees zutil'.split()]
        for d in ('common', 'decompress'):
            d = os.path.join(zstd, 'lib', d)
            lib += [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.endswith('.c')]

        pgo = os.path.join(self.out, 'pgo')
        use = ['-fprofile-use=' + pgo, '-fprofile-correction', '-Wno-error=coverage-mismatch']
        jobs = []
        for n, s in enumerate(sources + lib):
            name = os.path.splitext(os.path.basename(s))[0]
            o = '%s/%02d_%s.o' % (obj, n, name)
            own = [] if s in sources else ['-DZSTD_DISABLE_ASM', '-DZSTD_LEGACY_SUPPORT=0']
            if name in PROFILED:
                # where gcc looks for a relative object's profile: its full path with # for /
                to = os.path.join(pgo, os.path.realpath(os.path.join(self.src, o[:-2] + '.gcda')).replace('/', '#'))
                os.makedirs(pgo, exist_ok=True)
                shutil.copyfile(os.path.join(self.kit, 'pgo-linux', name + '.gcda'), to)
                own += use
            jobs.append((o, [cc] + flags + own + ['-c', s, '-o', o]))
        step(0.5, 'Building the runtime')
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 2) as pool:
            todo = [pool.submit(self.run, cmd, 'Building the runtime') for _, cmd in jobs]
            for n, t in enumerate(concurrent.futures.as_completed(todo), 1):
                t.result()
                step(0.5 + 0.35 * n / len(todo), 'Building the runtime (%d of %d)' % (n, len(todo)))
        step(0.86, 'Linking the runtime')
        exe = os.path.join(self.out, 'saturnwin.exe')
        self.run([cc] + flags + ['-Wl,--stack,67108864'] + [o for o, _ in jobs] +
                 ['-static-libgcc', '-L' + obj, '-L' + os.path.join(sdl, 'lib'), '-lmingw32', '-lSDL2main', '-lSDL2',
                  '-lvulkan-1', '-o', exe], 'Linking the runtime')

        step(0.97, 'Installing')
        runtime = os.path.join(self.data, 'runtime')
        os.makedirs(os.path.join(runtime, 'shaders'), exist_ok=True)
        if os.path.exists(os.path.join(runtime, '.kit-version')):   # until here the old runtime still plays
            os.remove(os.path.join(runtime, '.kit-version'))
        for n in os.listdir(shaders):
            if n.endswith('.spv'):
                shutil.copyfile(os.path.join(shaders, n), os.path.join(runtime, 'shaders', n))
        shutil.copyfile(os.path.join(sdl, 'bin', 'SDL2.dll'), os.path.join(runtime, 'SDL2.dll'))
        shutil.copyfile(exe, os.path.join(runtime, 'saturnwin.exe'))


def text_of(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def english(kit, data, n, sheet, source, version, repatch):
    """Makes English disc n from the player's disc, unless it was made from the same one by this patch version."""
    out = os.path.join(data, 'english')
    os.makedirs(out, exist_ok=True)
    stamp = os.path.join(out, '.patch-version' if n == 1 else '.patch-version-disc%d' % n)
    from_file = os.path.join(out, 'disc%d-source.txt' % n)
    if (not repatch and os.path.isfile(english_cue(data, n)) and text_of(stamp) == version and
            text_of(from_file) == source):
        say('English disc %d is already made for this version.' % n)
        return
    progress(0.65 + 0.08 * n, 'Making English disc %d (about a minute)' % n)
    if os.path.exists(stamp):
        os.remove(stamp)
    p = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', os.path.join(kit, 'patch', 'apply.py'), sheet, out])
    if p.returncode:
        raise SetupError('English disc %d could not be made (details above). It needs about 650 MB of free space.' % n)
    for path, text in ((from_file, source), (stamp, version)):
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text + '\n')


def english_cue(data, n):
    return os.path.join(data, 'english', 'Virus (English).cue' if n == 1 else 'Virus (English) (Disc %d).cue' % n)


def pick_discs(a, data, build):
    """{disc number: (sheet for apply.py, the player's cue)}. Discs 2 and 3 are optional: the ones given, else
    the ones used last time, else those beside disc 1 under Redump names, as in setup.ps1."""
    first = os.path.abspath(a.disc)
    discs = {1: (check_disc(first, 1, build), first)}
    for n in 2, 3:
        cue = getattr(a, 'disc%d' % n) or os.environ.get('VIRUS_DISC%d' % n)
        if cue and '{input:' not in cue:
            cue = os.path.abspath(cue)
            discs[n] = (check_disc(cue, n, build), cue)
            continue
        for cue in (text_of(os.path.join(data, 'english', 'disc%d-source.txt' % n)), first.replace('Disc 1', 'Disc %d' % n)):
            if cue and cue != first and os.path.isfile(cue):
                try:
                    discs[n] = (check_disc(cue, n, build), cue)
                    say('Found disc %d: %s' % (n, cue))
                    break
                except WrongInput:
                    pass
    return discs


def setup(a):
    kit = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(kit)
    # Virus.exe looks in the same places: the launcher's folder, or the app folder with portable.txt.
    data = os.path.abspath(a.data or os.environ.get('RECOMPLAUNCHER_DATA') or root)
    if data == root:
        open(os.path.join(root, 'portable.txt'), 'a').close()
    bios = os.path.join(data, 'bios', 'saturn.bin')
    game = os.path.join(data, 'game')
    runtime = os.path.join(data, 'runtime')
    stamp = os.path.join(runtime, '.kit-version')
    version = text_of(os.path.join(kit, 'runtime-version.txt'))
    patch_version = text_of(os.path.join(kit, 'patch-version.txt'))

    progress(0.01, 'Checking the BIOS and discs')
    if not os.path.isfile(a.bios):
        raise WrongInput('bios', 'The BIOS file is missing.')
    if os.path.getsize(a.bios) != 524288:
        raise WrongInput('bios', 'That BIOS is not 512 KB. Pick a Sega Saturn BIOS dump (.bin).')
    for d in ('bios', 'game', 'runtime', 'tools', 'build'):
        os.makedirs(os.path.join(data, d), exist_ok=True)
    discs = pick_discs(a, data, os.path.join(data, 'build'))

    if a.rebuild or text_of(stamp) != version or not os.path.isfile(os.path.join(runtime, 'saturnwin.exe')):
        if platform.machine() not in ('x86_64', 'AMD64'):
            raise SetupError('This needs a 64-bit Intel or AMD PC (this one is %s).' % platform.machine())
        libc, libc_version = platform.libc_ver()
        if libc != 'glibc' or [int(n) for n in re.findall(r'\d+', libc_version)[:2]] < [2, 34]:
            raise SetupError('This needs a Linux system with glibc 2.34 or newer, such as Ubuntu 22.04, Debian 12 or SteamOS '
                             '(this one has %s).' % (' '.join((libc, libc_version)).strip() or 'another C library'))
        Build(data, kit).build()
        with open(stamp, 'w') as f:
            f.write(version + '\n')

    for n, (sheet, source) in sorted(discs.items()):
        english(kit, data, n, sheet, source, patch_version, a.repatch)

    if not (os.path.exists(bios) and os.path.samefile(bios, a.bios)):
        shutil.copyfile(a.bios, bios)
    for name, to in (('console.bin', game), ('settings.ini', data)):
        if not os.path.exists(os.path.join(to, name)):
            shutil.copyfile(os.path.join(kit, 'game', name), os.path.join(to, name))
    # game.toml: the template, plus disc2/disc3 lines for the English discs that exist
    lines = []
    with open(os.path.join(kit, 'game', 'game.toml.in'), encoding='utf-8') as f:
        for line in f.read().splitlines():
            lines.append(line)
            if re.match(r'disc\s*=', line):
                lines += ['disc%d      = "../english/%s"' % (n, os.path.basename(english_cue(data, n)))
                          for n in (2, 3) if os.path.isfile(english_cue(data, n))]
    with open(os.path.join(game, 'game.toml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    try:
        movies(kit, data)
    except Exception as e:  # optional: never keeps the game from starting
        say('The movies could not be cleaned up (%s); the game shows its own.' % e)
    progress(1, 'Ready')


def movies(kit, data):
    """Cleaned-up movies (optional): an MPEG-1 copy of every movie, made with this system's ffmpeg.
    Without ffmpeg the game shows its own movies."""
    out = os.path.join(data, 'movies')
    script = os.path.join(kit, 'movies.py')
    cues = [english_cue(data, n) for n in (1, 2, 3) if os.path.isfile(english_cue(data, n))]
    with open(script, 'rb') as f:
        want = hashlib.sha256(f.read()).hexdigest() + ' ' + '|'.join(cues)
    if text_of(os.path.join(out, '.made')) == want:
        return
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg or not shutil.which('ffprobe'):
        say('ffmpeg is not installed, so the game shows its own movies. Install ffmpeg and run setup again '
            'for the cleaned-up movies.')
        return
    progress(0.92, 'Cleaning up the movies (a few minutes)')
    cmd = [sys.executable, '-I', '-X', 'utf8', script, '--out', out, '--ext', 'AVI', '--ffmpeg', ffmpeg]
    for c in cues:
        cmd += ['--disc', c]
    if subprocess.run(cmd).returncode == 0:
        with open(os.path.join(out, '.made'), 'w', encoding='utf-8') as f:
            f.write(want + '\n')
    else:
        say('Some movies could not be cleaned up; those show as the original. Setup tries again next time.')


def main():
    p = argparse.ArgumentParser(description='Sets up Virus in English (SaturnRecomp) on Linux.')
    # The single-dash spellings are the ones recomplauncher.json passes to both systems' setup steps.
    p.add_argument('--disc', '-Disc', required=True, help='your Virus (Japan) disc 1: its .cue')
    p.add_argument('--disc2', help='your disc 2 .cue (optional, needed to play past disc 1)')
    p.add_argument('--disc3', help='your disc 3 .cue (optional, needed for the last part of the game)')
    p.add_argument('--bios', '-Bios', required=True, help='your Sega Saturn BIOS (512 KB)')
    p.add_argument('--data', '-Data', help='the data folder (default: the one the launcher gives, else the app folder)')
    p.add_argument('-Install', help=argparse.SUPPRESS)
    p.add_argument('--rebuild', action='store_true', help='build the runtime again')
    p.add_argument('--repatch', action='store_true', help='make the English discs again')
    try:
        setup(p.parse_args())
    except WrongInput as e:
        say('wrong-input %s %s' % (e.which, e))
        say(str(e))
        return 1
    except SetupError as e:
        say(str(e))
        return 1
    except OSError as e:
        say('Setup could not read or write a file: %s' % e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
