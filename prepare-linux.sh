#!/bin/sh
# Setup for Linux. RecompLauncher runs this (see recomplauncher.json). To run it yourself, see "Linux" in README.md.
# Needs Python 3.8 or newer and glibc 2.34 or newer.
# Do not put the game's title in this file's name: RecompLauncher would take it for the game and Play it.
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || exit 1
if ! command -v python3 >/dev/null 2>&1 || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
    echo "Setup needs Python 3.8 or newer. Install python3 with your system's package manager, then try again."
    exit 1
fi
exec python3 -I "$here/kit/setup_linux.py" "$@"
