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
- Release steps: `py -3.14 tools/export_kit.py` (writes kit/patch), then `powershell -File tools\package.ps1`.
  Bump kit\patch-version.txt whenever the translation changes so installed copies remake their English disc.
- kit/patch ships English by (file, offset, crc32 of the Japanese line), speaker names keyed by crc32, the
  "Infec"/"tion" card glyphs and the stdlib-only tools. No Japanese text or game data (package.ps1 checks).
- `kit/patch/apply.py <cue> <out>` reproduces the dev build byte for byte (verified with plain Python 3.12).
- setup.ps1 = Baroque's (same pinned SaturnRecomp, patches, PGO, libchdr) + python in the MSYS2 package
  list + the English-disc step. Virus.exe = Baroque's launcher minus migration/disc repair, plus
  english_current() and --repatch. Data folder: %LOCALAPPDATA%\Virus-SaturnRecomp (portable.txt = app folder).

- Clean-install test (2026-11-27, portable folder from the zip): MSYS2 + packages + PGO runtime build +
  English disc all OK; the English disc matched the dev build byte for byte. Found: current MSYS2 ships
  SDL2 as sdl2-compat, which loads SDL3.dll (and SDL3 imports libiconv-2.dll); setup now copies every
  MinGW DLL the runtime needs by following import tables, on every run. Title card checked on that build.

## Still to do
- Wider in-game checks of later scenes, menus, the glossary, shops and mini-games.
- Title cards 2-6 are built but only card 1 has been checked in-game.
- Swap the Windows bitmap font (app936.fon) for an open-licensed 6x12 font before anything is shared.
- Discs 2 and 3; packaging as a kit like Baroque-SaturnRecomp.
