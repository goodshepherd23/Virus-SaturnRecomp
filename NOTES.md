# Virus (Hudson, 1997, T-14304G): English translation + SaturnRecomp

Disc 1 of 3 only for now (`D:\GameData\Virus (Japan) (Disc 1)`). Discs 2 and 3 go through the same pipeline once added.

## Running
- `game/game.toml` (Japanese disc), `game/game_en.toml` (patched disc in `out/`). `runtime/` holds saturnwin.exe (window)
  and saturnboot.exe (batch: arg 2 = instruction budget, `SATURN_PNG=file` writes the last frame).
- Always set `SATURN_SMPCFILE=console.bin` (run from `game/`), or the BIOS stops at the clock screen.
- BIOS: `bios/saturn.bin` (JP 1.01) works. The JP 1.003 BIOS hangs early in this runtime.
- Pad script: `SATURN_PADSEQ_FILE`, entries `cycle:lo:hi`. lo bits: 80 R, 40 L, 20 D, 10 U, 08 Start, 04 A, 02 C, 01 B.
  `work/pad1.txt` reaches the opening monologue; `work/pad_load.txt` opens LOAD and presses A.

## Build
    python -X utf8 tools/dump_script.py work/files script      # VIRUS.BIN -> script/ovNN.json (keeps English)
    python -X utf8 tools/dump_extra.py work/files script       # other files -> script/x_*.json
    python -X utf8 tools/merge_all.py                          # apply script/batches/w_*.tsv + propagate
    python -X utf8 tools/build.py "<JP track 1 .bin>" work/files script out
Translator tools: `export_chunk.py`, `check_batch.py`, `apply_tr.py`, `propagate.py`. Rules: `script/STYLE.md`.

## Formats
- `VIRUS.BIN`: 45 scene overlays, all loaded at 0x002A0000. `VIRUS.IDX` = 45 x (sector, size). Strings are inline
  Shift-JIS, 4-aligned, reached by absolute 32-bit pointers (95%+ of lines). Conversations are stored in reverse.
- Control codes are ASCII: `m####` box prefix, `c1 name c7` speaker, `c3` thoughts, `c2` highlight, `n` newline,
  `u` soft break, `}1kanji}2reading}` furigana, `g##` item icon, `z##`/`x##`/`a##`/`qz##`/`|` timing and layout.
- `FONT.DAT`: 3456 glyphs, 16x16 1bpp storage, but the game draws only the top-left **12x12**. The kanji run is
  dense in JIS order from glyph **453** (亜). English = two 6x12 letters per kanji glyph (2965 slots).
- Text box: 3 lines x 40 columns. The third line overlaps the command bar (same as long Japanese boxes). It could be
  tightened later by shrinking the furigana line gap in the renderer (not done).
- Other text: `1ST_READ.PRG` (0x06004000), `DICTIO.BIN` (0x00280000), `TESHMES.BIN` (0x00293000),
  `S*PROG.BIN`/`AIS_PROG`/`SUBXPROG`/`S18BPROG`/`POLMAP` (0x002D0000), `POLMAP2` (0x002DC000),
  `ITEMDATA.BIN` (40-byte records, 20-byte name field at +8). `TELEPHON.BIN` = hidden dev message, never shown.

## RAM rules (build.py enforces)
- Each scene keeps ~0x150-0x200 bytes of variables right after its end, so relocated strings start after that.
- Scenes must end below 0x002D0000, where S*PROG modules load. Scene 1 already exceeds that and uses 0x002E0000+,
  so its limit is 0x002E0000 (0x2D8000-0x2FFFFF observed all zero during scene 1).
- Program files must fit their original size. DICTIO may grow to 0x293000, TESHMES to 0x2A0000.
- `VIRUS.BIN` is moved to the end of the data track when it grows; the game loads it fine (verified in-game).

## Status (2026-11-27)
- All 26,904 lines translated (my chapter 1 batches plus two workflows: 101 chunks, each translated then
  reviewed against the Japanese). Font: `tools/font6x12.py`, drawn for this project (no Windows font).
- The full English disc (`out/Virus (English).cue`) boots and plays through the intro into chapter 1 with
  English text. Only the opening and the LOAD screen have been checked in-game so far.
- Packer: every translated slot joins one pool, identical strings stored once. All scenes fit their RAM limit
  (tightest: scene 6, 1.8 KB spare). Modules at 0x2D0000 may grow to 0x2DC000 (no references above them).
- 1ST_READ: `SKIP` (data that looked like text: translating it broke boot) and `TABLES` (fixed-stride label
  tables, kept in place) live in `tools/dump_extra.py`. ITEMDATA: 89 name records + 89 descriptions packed
  back to back (repacked in order, 3,310 of 3,576 bytes).
- Lines without kana/kanji (full-width Latin banners) keep the original text: those glyphs are untouched.

## Chapter title cards (SKANS01-06.BIN)
- Loaded to 0x200000. Chain of blocks `[u32 size][payload]` (4-byte aligned, u32 0 terminator). Compressed
  payloads start `[u8 method][u24 unpacked size]`; method 1 = LZSS (`tools/lzss.py`, from 1ST_READ 0x06033F56).
- The last three blocks are the letter sprites, their palette (256 BGR555) and the typewriter script.
  Letters: u16 count, then `u16 type (0x04xx), u16 w, u16 h, pixels` (8bpp, index 0 transparent).
  Script: frames of `count, count x (glyph, (w/8)<<8|h, x, y)`, y relative to the 30-px letterbox.
- Each card is pre-rendered art cut into letter sprites. Glyphs 0 and 1 (感 染) are replaced with
  "Infec" + "tion" (`tools/cards.py`, Segoe UI Semibold, neutral palette entries) and line 1 is re-centred
  in every frame. Titles: Blue Metal, Zähinell, Violet, Nuremberg Incident, Net Army, Cyber Drug.
- `py -3.14 tools/cards.py work/files work/cards [font.ttf]` then `build.py` picks up work/cards.
  Verified in-game for card 1.

## Kit (dist\Virus-SaturnRecomp-v0.1.0-windows-x64.zip)
- Public repo: https://github.com/goodshepherd23/Virus-SaturnRecomp (kit sources only; .gitignore keeps out
  bios/, game/, out/, work/, runtime/, dist/, script/). v0.1.0 released 2026-11-28 with the zip.
- Release steps: `py -3.14 tools/export_kit.py` (writes kit/patch), commit, bump
  kit\kit-version.txt and push the tag vX.Y.Z. GitHub Actions (.github/workflows/release.yml) runs tools\package.ps1
  with the pinned llvm-mingw and makes a draft release. Scan both draft files on VirusTotal before publishing:
  RecompLauncher holds an update when 3 or more engines flag any file (v0.1.10's Linux download had 6 of 74).
  Bump kit\patch-version.txt whenever the translation changes so installed copies remake their English disc.
- kit/patch ships English by (file, offset, crc32 of the Japanese line), speaker names keyed by crc32, the
  "Infec"/"tion" card glyphs and the stdlib-only tools. No Japanese text or game data (package.ps1 checks).
- `kit/patch/apply.py <cue> <out>` reproduces the dev build byte for byte (verified with plain Python 3.12).
- setup.ps1 = Baroque's (same pinned SaturnRecomp, patches, PGO, libchdr) + python in the MSYS2 package
  list + the English-disc step. Virus.exe = Baroque's launcher minus migration/disc repair, plus
  english_current() and --repatch. Data folder: see "Data folder" at the end.

- Clean-install test (2026-11-27, portable folder from the zip): MSYS2 + packages + PGO runtime build +
  English disc all OK; the English disc matched the dev build byte for byte. Found: current MSYS2 ships
  SDL2 as sdl2-compat, which loads SDL3.dll (and SDL3 imports libiconv-2.dll); setup now copies every
  MinGW DLL the runtime needs by following import tables, on every run. Title card checked on that build.

## Still to do
- Wider in-game checks of later scenes, menus, the glossary, shops and mini-games.
- Title cards 2-6 are built but only card 1 has been checked in-game.
- Swap the Windows bitmap font (app936.fon) for an open-licensed 6x12 font before anything is shared.
- Discs 2 and 3; packaging as a kit like Baroque-SaturnRecomp.

## Missed lines found 2026-11-28 (while adding subtitles)
- Every line naming U-10 Kirk (Tootenkirk) was skipped by the dumpers: his name starts with the NEC character
  `Ⅱ` (0x8755), which Python's `shift_jis` rejects. The dumpers now fall back to `cp932` only when strict
  decoding fails, so every other line keeps its text and checksum. 269 pointed-to lines were added.
- Text-box strings that no 32-bit pointer reaches (or whose pointer's last byte is ASCII, so the scan started
  a byte early) are now dumped by `loose_boxes()` in `tools/dump_script.py`: a `(qz##)m####...` string that
  starts after a NUL, a RAM pointer or a control byte. Unreferenced ones are `fixed` (translated in place,
  must fit). 102 more lines, e.g. the S13PROG Cut-NS tutorial, shop prompts, save-RAM errors and the
  Tootenkirk phone greetings in 1ST_READ. `tools/find_undumped.py` lists anything still missed (0 now).
- Translated in `script/batches/new_{a,b,c}.tsv` (ids from `work/new_unique.json`, applied by
  `tools/apply_new.py`). Tootenkirk lines write the name explicitly (`{c1}Tootenkirk {c7}"..."`).

## Subtitles for spoken movies and voice clips
- Voices: `ADPCM.DAT` = 1481 AIFF-C clips ('APCM' chunk = CD-XA 4-bit ADPCM, 18.9 kHz mono; 18 sound groups
  per 2324-byte sector payload, then 20 pad bytes). `ADPCM.IDX` = u32 BE sector offsets. `tools/xaclip.py`
  decodes them. Movies: 143 Duck TrueMotion AVIs, 122 with DK4 ADPCM audio (ffmpeg decodes both).
- Whisper (faster-whisper large-v3, `D:\Tools\whisper`, ffmpeg in `D:\Tools\ffmpeg`): `tools/transcribe.py`
  (VAD on) and `tools/transcribe_full.py` (VAD off, word times). `tools/subs_match.py` scores each speech
  segment against the script (character bigrams, furigana base + reading); under ~0.5 = no text box.
  Almost every voiced line and movie already has a text box. Only OPA (opening narration, 15 cues) and
  S090_1 (Sarge's Blue Metal voice-over, 39.5-168.5 s, 25 cues) have speech without one; OPB/OPC are music
  (Whisper writes "ご視聴ありがとうございました" on silence; subs_view.py filters these).
  Voice clips: `tools/transcribe_packed.py` joins clips into 28 s chunks (one 30 s Whisper window each;
  per-clip runs cost a full window for a 4 s clip). The `m####` codes in boxes are not clip numbers.
  Cue sources: `work/opa_subs.py`, `work/s090_subs.py` (JP + EN; timing: start -0.1 s, end +0.5 s,
  at least 1.5 s, stops 0.15 s before the next). Lines are hand-wrapped with '|' at 44 characters.
  `tools/subs_voices.py` scores whole clips; every low one was checked against all disc text
  (`work/rawfind.py`) and with large-v3 (`work/careful_voices.py`). Result: 8 clips with no box
  (216 227 235 240 640 1009 1010 1083, cues in `work/voice_subs.py`). Clips 351-418, 672, 685, 944,
  1035, 1131, 1241, 1271, 1277 are spoken in English (STAND briefing, alarms). 1468-1480 are the
  "don't play track 1" CD-player skit, never heard in game.
- Runtime: `kit/patches/0009-subtitles.patch` (cdblock.c starts a run's clock when the game TAKES one of
  its sectors with GetSectorData/GetThenDelete; hooking the drive's reads fired ~11 clips early, because
  voice playback issues one long PlayDisc and the buffer fills ahead. Timed in emulated cycles; the
  Nuklear overlay draws the line). Checked in game 2026-11-28 with a "voice clip N" file
  (`work/voice_test_subs.py`, scripted pad `work/pad1.txt`): Sarge's opening thoughts showed 346-350
  and 213-214, matching the transcripts. `apply.py` writes `subtitles.txt` beside
  the English disc from `kit/patch/subtitles.json` (exported from `script/subtitles.json`).
  `Subtitles=0` under [Video] in settings.ini turns them off (RecompLauncher setting "Subtitles").

## Discs 2 and 3 (2026-11-30)
- All three discs carry the same script files byte for byte (VIRUS.BIN, 1ST_READ, FONT.DAT, ITEMDATA, DICTIO,
  TESHMES, S*PROG, SKANS01-06, ADPCM.IDX/DAT): `work/cmp_discs.py`, `work/cmp_patched.py`. Only movies and
  ABS.TXT differ, so the disc-1 translation covers the game. `apply.py` takes any disc (IP.BIN "CD-n/3") and
  writes "Virus (English) (Disc N).cue" + "...(Disc N).subtitles.txt"; audio tracks are copied with the source
  cue's TRACK/INDEX lines (discs 2/3 have 4-5 tracks).
- Discs 2/3 have no NEW GAME (title menu = LOAD/BACK UP/OPTION). Both list no disc-1 save.
- Movies: 620 with audio not on disc 1 by content (`work/extract23.py` -> work/av23/dN_NAME.AVI, index.json);
  names repeat across discs with different content, so subtitles.json "movies" is a list of {name, size,
  sha1, cues} and apply.py finds them by hash. Transcribed with transcribe_packed (63 have speech).
- Disc swap (runtime patch 0010): game.toml disc2/disc3, all discs opened at start. Swap = tray OPEN (90
  fields, status forced in respond(), DCHG|EFLS, buffers emptied) -> new disc + iso -> BUSY (45 fields) ->
  PAUSE + DCHG; "Disc N" drawn by the subtitle overlay. F4 = next disc. Voice clips 1464/1465/1466 say
  "please insert disc N" in Japanese: subtitles.json "swaps" makes them S tracks, and the runtime swaps 3 s after
  the game takes one. SATURN_BOOT_DISC=N boots disc N (testing). F4 mid-game drops to the BIOS CD player, as
  opening the lid does on hardware. The game's own prompt has NOT been reached in testing (no end-of-disc-1
  save); the user's backup.bin holds only HU_VIRUS_01, which is not a story save.

## v0.1.4 (2026-12-16): S018 subtitles, slow-movie timing, antivirus
- Player report (v0.1.3): no subtitles on the second movie. That is S018.AVI, Sarge's dream as he wakes at the
  start of chapter 1 (73 s, voice-over 8-70 s). The same monologue is in the script as thought boxes (ov01
  0x13664-0x138f8), so subs_match.py scored it as "has a text box", but the game plays S018 INSTEAD of those
  boxes: checked in game, the first box after the movie is "(Two days ago I left Blue Metal..." (0x135e0).
  Movie subtitles cannot be trusted to "matches the script" alone; other movies that matched may need the
  same in-game check. 15 cues added to kit/patch/subtitles.json directly (script/ and work/ from the first
  pass were not kept; english wording follows the ov01 boxes). Timings from faster-whisper word times.
- Runtime: the game takes S018's sectors in bursts ~0.8-1.0 s apart (logged with a SATURN_SUBLOG debug
  build). 0009 restarted a track's clock after a 0.5 s gap, so S018's clock went back to 0 every burst and no
  line ever showed (OPA streams continuously, so it worked). Patch 0011: restart only on a new track, its first
  sector taken again, or a 3 s gap; an M track's lines hide once another file's sector is taken after its
  last one (its clock is kept), or after 2.5 s without reads. S018 checked in game with 0011 (all 15 lines, cleared at the room scene). S090_1 (108 KB/s)
  should have had the same problem; not reached in play.
- Antivirus: Kaspersky (PDM:Trojan.Win32.Generic) stopped setup on setup.ps1 and msys2-base sfx.exe. Setup
  now downloads msys2-base-x86_64-20260927.tar.xz and unpacks it with the embeddable Python 3.14.11 from
  python.org (PSF-signed, SHA-256 pinned, removed after), prepare-virus.cmd no longer passes -WindowStyle
  Hidden, and prepare.ps1 runs setup.ps1 in-process instead of a second PowerShell (discs 2/3 are splatted
  as a hashtable: an array binds positionally in-process). MSYS2 unpacks to tools\msys64.unpack and is moved
  into place only when complete. Clean setup via
  prepare-virus.cmd passed; not tested against Kaspersky itself.

## v0.1.5 (2026-12-16): subtitles for every spoken movie
- Player-facing finding: the game never shows text while a movie plays. Each spoken movie's lines are in the
  script as boxes, but no code ever displays them (S018 was the first case found; the same holds for all of them).
- How it was proved (tools/sh_calls.py, tools/msg_reach.py): scene code shows a box with `msg(id, a, b)`, the
  overlay's syscall stub `mov #9,r1; mov #1,r2; trapa #33` (ov01 0x2cecd4). Every call passes a constant id;
  msg(n) shows entry n+1 of the overlay's message table (the pointer run holding the box pointers; ov01 0x34e60).
  Checked in game: msg(1456) after S018 shows "Two days ago..." (table entry 1457). A box is "shown" if some msg
  call reaches it. Tracer details that mattered: keep r8-r14 across calls (SH ABI), and skip literal-pool words
  (targets of PC-relative loads), or pool data decoded as code clobbers the register holding msg.
- Of the spoken movies, only the short battle cries, and four whose lines are shown boxes (NEW009A/B, Donna's
  videophone; S443_1 and S446_1, Gary's garden, `|`/z60 timed boxes), have on-screen text. Everything else matched
  only unshown boxes.
- Cues (tools/subs_align.py): find the scene's unshown boxes from strong matches (largest cluster of indexes,
  gap <= 20), align Whisper segments to them monotonically (boxes run in descending index order over time; a
  segment may cover up to 3 boxes, each must add 2+ bigrams of its own), one cue per box with its English from
  kit/patch/english.json (quotes, codes and speaker names dropped, wrapped at 44, long boxes split at sentences),
  timed with the NOTES rules above. Hand fixes in tools/subs_manual_disc1.json and subs_manual_disc23.json
  (Whisper garbles, short interjections, skips). tools/subs_merge.py writes kit/patch/subtitles.json (keeps OPA,
  S018 and S090_1's hand-made voice-over cues). Rebuild: subs_align.py on work/movies.jsonl and
  work/movies23.jsonl (disc 2/3 movies not on disc 1, transcribed with GPU Whisper, keys "d2/NAME.AVI"), then
  subs_merge.py. tools/subs_classify.py lists shown/hidden/no-match speech per movie; subs_find_box.py looks up a line.
- Whisper's no_speech_prob is unreliable here: whole conversations (S025_1's first 28 s, Donna's confession in
  S496_1 127-222 s, Melody in S453_1) have p 0.6-0.83. subs_align keeps a segment with p >= 0.6 when it matches
  a box at 0.7+.
- Result: 76 movies, 506 cues (disc 1: 28 movies, disc 2: 16, disc 3: 38 by content). patch-version 5 so
  installs remake the English discs and subtitle files. Runtime loads them (39/27/49 tracks). NOT seen in game
  yet beyond S018: reaching S025_1 (the hologram in Sarge's room) needs the room's move controls (L = Move;
  the d-pad moves the arrow, edge arrows turn), which the scripted pad did not manage.
- Not subtitled: battle cries and chants (S01_*, S02_*, X01-X04, H01_AT3, J01_AT3/AT4/BR, D02_AT3), screams
  (S136_1, S138A-D, S314_1's end), S_UP3 and S344_1 (unclear, no box).

## v0.1.8: data folder

- Order in Virus.exe (find_data): RECOMPLAUNCHER_DATA (set by RecompLauncher and Quiver, `recompdata` in the app
  folder), portable.txt, an existing `recompdata\game\game.toml` (Virus.exe started by hand in a launcher install),
  %LOCALAPPDATA%\Virus-SaturnRecomp. prepare.ps1 gets the launcher's folder as -Data {data}.
- RecompLauncher's rules (docs/DEVELOPERS.md, "Moving to {data}"): list only the new places, the same number of
  `saves` entries in the same order (its copies are matched by position), and no code that copies old files over.
  It copies the saves it has listed after every session, so older players restore from the Saves tab; portable.txt
  players had no copies and must copy backup.bin by hand. Say so in the release notes.
- GCC's profile file repeats the source path inside the profile folder. In out\runtime-build\profile it passed 260
  characters once the data folder was longer than 77, which silently gives the slower standard build. setup.ps1 now
  uses build\pgo: good up to 95.

## Linux package (2026-12-26, for v0.1.9)
- Issues #9 and #10: under Wine/Proton powershell.exe is a placeholder that does nothing and returns 0, so setup "worked"
  and Virus.exe then exited 1. The launcher and prepare-virus.cmd now ask PowerShell for exit code 42 first.
- kit/setup_linux.py is Baroque's (same pinned downloads, compiler and flags) with Virus's discs, game.toml and movies.
  It builds natively and runs kit/patch/apply.py; its English discs are byte-identical to setup.ps1's.
- Raise kit/runtime-version-linux.txt whenever kit/runtime-version.txt goes up, or for a Linux-only runtime fix.
- kit/pgo-linux: when sh2_interp.c, m68k.c, scsp.c or scsp_dsp.c change, record it again with this package's own GCC. In a
  copy of the kit change `use` in setup_linux.py to ['-fprofile-generate=' + pgo], drop the copyfile line below it, add
  '-lgcov' to the link, run setup, play the opening under Wine, then copy out/pgo/*.gcda under their plain names.
- Objects must be compiled with relative paths (out/obj/...): GCC identifies private functions in a profile by the
  object path as given. With full paths (Baroque v0.1.15) the profile fits only the folder it was recorded in and 53
  functions silently lose it. After a build in another folder, `grep -c missing-profile setup.log` must say 0.

## Setup stuck at 10% (2026-12-28, store report on v0.1.9)
- prepare.ps1 printed "progress 0.1" once and nothing until the end, so every stall (or slow download) looked like 10%.
  setup.ps1 now prints a progress line per stage when prepare.ps1 passes -LauncherProgress.
- One stall reproduced: MSYS2's first start (etc/post-install/07-pacman-key.post) runs `pacman-key --refresh-keys`. A key
  server that accepts the connection and never answers holds it with no time limit, and setup hid the output. setup.ps1
  removes that line before the first start. The report had no log, so this is the likely cause, not a proven one.
- To test: in a fresh MSYS2 set KEYSERVER='hkp://127.0.0.1:<port>' in usr/bin/pacman-key and listen there silently. A
  second start after killing the first gets past it (the keyring folder already exists).
- RecompLauncher's schema has no prepare.timeout, so ours was removed: nothing outside setup.ps1 can be counted on to stop it.
