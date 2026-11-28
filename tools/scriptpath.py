"""Map a script id to its JSON file: '5' -> script/ov05.json, 'x_DICTIO_BIN' -> script/x_DICTIO_BIN.json."""
import glob, os


def json_path(sid):
    sid = str(sid)
    return f'script/ov{int(sid):02d}.json' if sid.isdigit() else f'script/{sid}.json'


def all_paths():
    return [f'script/ov{k:02d}.json' for k in range(45)] + sorted(glob.glob('script/x_*.json'))
