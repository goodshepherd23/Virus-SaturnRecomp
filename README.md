# Virus (Sega Saturn) in English, on SaturnRecomp

Play Hudson's **Virus** (Sega Saturn, 1997) **in English** natively on Windows, on
[SaturnRecomp](https://github.com/sonsegajp/SaturnRecomp) by sonsegajp, an experimental clean-room Sega Saturn
runtime. This kit contains a complete English translation of all three discs and a tool that applies it to your
own discs.

> **You need your own game and BIOS.** This kit contains no Sega BIOS, no game data and no SaturnRecomp code.
> It ships only the English text, an original 6x12 font and the new title-card lettering. On first launch it
> builds SaturnRecomp from the author's public source and makes the English discs from your discs.

## What's translated

- **All of the game's text**: about 27,000 lines of dialogue, Sarge's thoughts, hotspot names, items and item
  descriptions, the STAND glossary, shops, menus, system messages and the mini-game programs. Discs 2 and 3
  carry the same script files as disc 1, so the same translation covers the whole game.
- **Chapter title cards**: 感染 is replaced with "Infection" in the card style (Infection #01 to #06).
- Already English on the original disc and unchanged: the title screen, command bar, save screens and the
  English chapter names.

- **Subtitles for the spoken movies**: the game shows no text while its movies play, so every spoken movie on
  all three discs is subtitled in English: the opening narration, Sarge's dream, the doctor on the comatose squad,
  the news reports, the virus briefings, the arguments with Colonel Gary, Donna's confession and the ending.
  The lines follow the game's own script, translated like the rest. Spoken lines outside movies already come with
  a text box; the few voice clips without one are subtitled too. Battle cries are not subtitled. Turn subtitles
  off with the RecompLauncher setting *Subtitles*, or `Subtitles=0` under `[Video]` in `settings.ini`.

## Cleaned-up movies

The game's movies are Duck TrueMotion at 320x180, 15 frames a second, in 15-bit colour: blocky steps, colour
bands and dither. Setup makes a cleaned copy of every movie on your discs (denoised, debanded, upscaled 2x to
640x360) as high-quality **MPEG-1**, and the runtime shows it in place of the game's own decode, frame for frame,
scaled smoothly to your screen. Subtitles still draw on top. No detail is invented: the copy is made from the
same frames, so it is the disc's picture without the codec's artifacts. Switch back with the RecompLauncher
setting *Movies* (*Original*), or `Movies=0` under `[Video]` in `settings.ini`.

## What you need

- Windows 10 or 11, 64-bit, with a Vulkan-capable GPU.
- **Virus (Japan), product T-14304G V1.001**, discs 1, 2 and 3, each as a Redump-style **CUE/BIN** (track 1
  MODE1/2352 plus the audio tracks), dumped from your own discs. Disc 1 is enough to start; discs 2 and 3 are
  needed to play on past disc 1. The patcher checks every file it changes, so a modified or different version
  is refused.
- **A Sega Saturn BIOS** dumped from your own console (512 KB). Japanese v1.01 is the one tested; the JP v1.003
  BIOS does not boot in this runtime.
- About **5 GB** of free space and an internet connection for the first launch.

## Install

**Quiver Launcher or RecompLauncher:** add Virus (English) from the catalog. RecompLauncher asks for your
disc 1 `.cue`, optionally discs 2 and 3, and your BIOS, runs the whole setup for you, and shows the game's
settings.

**By hand:** extract the release zip anywhere and run `Virus.exe`. On first launch a setup window opens:

1. It asks for your Saturn BIOS, then your Virus disc 1 `.cue`, and checks both.
2. It downloads a portable MSYS2 (GCC and Python, about 1 GB, kept in `tools\` in the data folder), verified
   by checksum. MSYS2 comes as its `.tar.xz` and is unpacked with the official embeddable Python from
   python.org (signed by the Python Software Foundation, deleted afterwards).
3. It downloads SaturnRecomp at a fixed commit (`26c9715`), applies the runtime fixes from the Baroque kit and
   builds the runtime (5 to 10 minutes).
4. It makes the English discs from your discs (about a minute each) in `english\` in the data folder. Discs 2
   and 3 are found automatically when they sit beside disc 1 under Redump names (`...(Disc 2)\...(Disc 2).cue`).
5. It adds ffmpeg to the build tools and makes the cleaned-up movies in `movies\` in the data folder (2 to 3
   minutes per disc, about 850 MB for all three). If this step fails, the game still starts and shows its own movies.
6. The game starts. Later launches start straight away.

| Command | What it does |
| --- | --- |
| `Virus.exe` | play (sets up first if needed) |
| `Virus.exe --setup` | choose another disc or BIOS |
| `Virus.exe --repatch` | remake the English discs (after a kit update) |
| `Virus.exe --rebuild` | rebuild the runtime from source |

Setup skips the disc question when it finds a `.cue` in a `disc` folder next to `Virus.exe` or in the data
folder.

### Linux (Proton or Wine)

From v0.1.9 there is a Linux download, `Virus-SaturnRecomp-v<version>-linux-x64.tar.gz`. Its setup builds the same
game without PowerShell, and `Virus.exe` then runs through Proton or Wine.

- **RecompLauncher:** install the Linux build and run its setup. If you already have the Windows build, open the
  game's settings, choose **Change Build...** and pick the Linux one; updating alone keeps the Windows build.
- **By hand:** extract the download and run its setup, then start `Virus.exe` with Proton or Wine. Leave out
  `--disc2` and `--disc3` if you only have disc 1.

  ```
  ./prepare-linux.sh --disc /path/to/disc1.cue --disc2 /path/to/disc2.cue --disc3 /path/to/disc3.cue --bios /path/to/saturn-bios.bin
  ```

It needs a 64-bit Intel or AMD PC, glibc 2.34 or newer (Ubuntu 22.04, Debian 12, SteamOS or later) and Python 3.8
or newer; no root and no compiler. The cleaned-up movies are made with your system's `ffmpeg`. Without it the game
shows its own movies; install `ffmpeg` and run the setup again to add them. Add `--rebuild` to build the runtime
again, or `--repatch` to remake the English discs.

The Windows download cannot set itself up on Linux: Wine and Proton only have a placeholder for PowerShell, which
does nothing and reports success. Up to v0.1.8 setup then looked finished and the game closed at once with code 1.
The author tests the Linux setup on Ubuntu with Wine, not with Proton.

## If your antivirus stops setup

Setup downloads build tools and compiles the runtime on your PC, which some antivirus programs' behaviour
detection mistakes for malware (for example Kaspersky's "PDM:Trojan.Win32.Generic" on `setup.ps1`). Nothing
in this kit is malicious: every script is plain text you can read, and every download comes from GitHub
(MSYS2, SaturnRecomp, libchdr) or python.org and is checked against a fixed SHA-256 before use. Since v0.1.4
setup no longer runs MSYS2's self-extracting `.exe` and no longer starts a hidden PowerShell window, which is
what such detections react to. If yours still stops it, allow the app folder and
the data folder (see "Where your files live") in the antivirus, run setup again, and please report it (with the
antivirus name and the detection name) so it can be reported to the vendor as a false positive.

`Virus.exe` is a small, unsigned launcher, and some antivirus engines flag programs that do what it does:

- It runs `kit\setup.ps1` in PowerShell for setup. Before that it runs PowerShell once, hidden, to check that it
  works (Wine and Proton only have a placeholder).
- It starts the game, `runtime\saturnwin.exe`, which setup built on your PC.
- It runs Windows' `powercfg.exe`, hidden, to switch the power mode while you play and to put it back.
- If you plugged in or unplugged while playing, it leaves a hidden copy of itself running
  (`Virus.exe --restore-power`) that puts the other power source's setting back once you switch to it, then
  exits. It gives up after a week.

From v0.1.11, releases are built by GitHub Actions from this repository's source
(`.github/workflows/release.yml`). To check that your download is one of those builds:

`gh attestation verify Virus-SaturnRecomp-v0.1.11-windows-x64.zip --repo goodshepherd23/Virus-SaturnRecomp`

## Controls

| Saturn | Keyboard | Xbox-style controller |
| --- | --- | --- |
| D-pad | Arrow keys or WASD | D-pad or left stick |
| Start | Enter | Start |
| A / B / C | Z / X / C | A / B / RB |
| X / Y / Z | R / T / Y | X / Y / LB |
| L / R | Q / E | LT / RT |

**F1** opens the runtime's settings. **F4** changes the disc (1, 2, 3, round). **Esc** quits. The game starts
fullscreen; turn that off in F1 or with `Fullscreen=0` in `settings.ini`.

## Where your files live

Everything the game makes is in one data folder: `bios\`, `game\backup.bin` (your saves), `settings.ini`,
`english\` (the English disc made from yours), `movies\` and the build cache. Updates leave it alone.

- **From RecompLauncher:** `recompdata` inside the game's folder. The launcher moves it with the game to another
  drive, backs up your saves from it, and removes it with the game. `portable.txt` makes no difference here.
- **By hand:** `%LOCALAPPDATA%\Virus-SaturnRecomp`, or the app folder itself with an empty `portable.txt` next to
  `Virus.exe`. In a folder the launcher has set up, `Virus.exe` uses the launcher's `recompdata`.
- **`prepare-linux.sh` by hand:** the app folder itself (it adds `portable.txt` there, which `Virus.exe` looks for).

**Coming from v0.1.7 or older in RecompLauncher:** those versions kept everything in
`%LOCALAPPDATA%\Virus-SaturnRecomp`. After updating, setup runs in full once more in the new place, and the game
starts without your saves. Restore them in the game's Saves tab, or close the game and copy `game\backup.bin` and
`settings.ini` from the old folder (from the game's folder, if you used `portable.txt`) to the same places in
`recompdata`. Once your save loads you can delete the old `%LOCALAPPDATA%\Virus-SaturnRecomp`; move out any disc or
BIOS files of your own first.

## Known limits

- Changing discs: when the game asks for the next disc, the runtime puts it in by itself ("Disc 2" shows on
  screen). If it ever doesn't, press **F4**. This hand-over has not been played through yet: there was no save
  from the end of disc 1 to test it with. Please report how it goes.
- Some text boxes use their full three lines, and the third line can touch the command bar, as long Japanese
  boxes do.
- Only the opening of chapter 1 and the save screens have been checked in play so far. Please report any box
  that runs off its window or any line that reads wrong, with the scene, so it can be fixed.

## How it works

The translation lives in `kit\patch\english.json` as English text keyed by file offset (with only a checksum of
each Japanese line). `kit\patch\apply.py` reads the Japanese script from your disc, puts the English in, draws
two 6-pixel letters into each kanji glyph of the game font, repacks the strings within each scene's memory
limits, rebuilds the title cards, and writes a new CUE/BIN with valid sector checksums. Everything else comes
from your disc.

Subtitles come from `kit\patch\subtitles.json`. `apply.py` turns them into a subtitle file beside each English
disc (`subtitles.txt` for disc 1, `Virus (English) (Disc N).subtitles.txt` for the others), listing the disc
sectors of each movie or voice clip; movies are found by their content, since the discs reuse names. A small runtime patch
(`kit\patches\0009-subtitles.patch`, timing fixed for slow movies by `0011-subtitle-movie-timing.patch`)
starts a line's clock when the game takes that file's sectors and draws the text at the bottom of the screen.

Cleaned-up movies are `kit\movies.py` (setup) and `kit\patches\0012-cleaned-movies.patch` (runtime). Setup finds
every movie on the discs by content, and for each writes a tiny fingerprint of every original frame (a 12x8 grid
of colours) and the cleaned MPEG-1 copy, one picture per frame. The game draws each movie frame as one VDP1 sprite
of the movie's size; the runtime fingerprints that sprite, finds the movie and frame it is, decodes that picture
with [pl_mpeg](https://github.com/phoboslab/pl_mpeg) (MIT, downloaded at a fixed commit and checked) and draws it
over the sprite's place. Because it follows the picture itself, slow or skipped frames stay in step, and a screen
that matches no movie is left alone.

The two CPUs of the Saturn spend much of this game waiting for each other. `kit\patches\0014-skip-wait-loops.patch`
lets the runtime jump over two such wait loops to the end of the current time slice, only when nothing can end the
wait before then, so the game sees exactly the same machine for far less work. `0013-movie-worker-thread.patch`
moves finding and decoding the cleaned movie pictures off the game's thread. `kit\pgo` holds the compiler profile
that goes with these patches (`kit/pgo-linux` for the Linux download's compiler); it has to be made again when
the CPU code changes. The Linux download has `prepare-linux.sh` and `kit/setup_linux.py` in place of `kit\setup.ps1`.

Disc changes are `kit\patches\0010-disc-swap.patch`: every disc is opened at start, and a swap opens the tray,
puts the other disc in and spins it up, as a player swapping discs by hand would. The game's own "Please insert
disc N" voice clip triggers it.

## Credits and licence

- Translation, patch tools, 6x12 font and this kit: MIT licensed, see `LICENSE`.
- [SaturnRecomp](https://github.com/sonsegajp/SaturnRecomp) by sonsegajp, built on your PC from its source.
- Runtime fixes from the Baroque SaturnRecomp kit.
- [pl_mpeg](https://github.com/phoboslab/pl_mpeg) by Dominic Szablewski (MIT) decodes the cleaned movies;
  [FFmpeg](https://ffmpeg.org) (from MSYS2, run at setup only) makes them.
- Virus (C) 1997 Hudson Soft. This is an unofficial fan translation; it is not affiliated with Hudson or Konami.
