"""Transcribe WAV/AVI files with faster-whisper (Japanese).
Usage: transcribe.py out.jsonl file...   (files already in out.jsonl are skipped)
Env: WHISPER_MODEL (large-v3), WHISPER_THREADS (10), FFMPEG (path to ffmpeg.exe)."""
import sys, json, os, subprocess
import numpy as np
from faster_whisper import WhisperModel

FF = os.environ.get('FFMPEG', 'D:/Tools/ffmpeg/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe')


def load(f):
    raw = subprocess.run([FF, '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


out = sys.argv[1]; files = sys.argv[2:]
done = set()
if os.path.exists(out):
    for l in open(out, encoding='utf-8'):
        done.add(json.loads(l)['file'])
model = WhisperModel(os.environ.get('WHISPER_MODEL', 'large-v3'), device='cpu', compute_type='int8',
                     cpu_threads=int(os.environ.get('WHISPER_THREADS', '10')), download_root='D:/Tools/whisper/models')
with open(out, 'a', encoding='utf-8') as o:
    for f in files:
        name = os.path.basename(f)
        if name in done:
            continue
        segs, info = model.transcribe(load(f), language='ja', beam_size=5, vad_filter=True,
                                      vad_parameters=dict(min_silence_duration_ms=300),
                                      condition_on_previous_text=False)
        segs = [dict(s=round(x.start, 2), e=round(x.end, 2), t=x.text.strip(), p=round(x.no_speech_prob, 2)) for x in segs]
        o.write(json.dumps(dict(file=name, dur=round(info.duration, 2), segs=segs), ensure_ascii=False) + '\n')
        o.flush()
        print(name, len(segs), flush=True)
