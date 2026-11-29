"""Transcribe many short WAV clips quickly: clips are joined (with 1.5 s of silence between) into chunks of up
to 28 s, so Whisper encodes one 30 s window per chunk instead of per clip. Each segment goes back to the clip
its midpoint falls in. Output rows match transcribe.py.

Usage: transcribe_packed.py out.jsonl file...   (files already in out.jsonl are skipped)
Env: WHISPER_MODEL (large-v3-turbo), WHISPER_THREADS (10), FFMPEG."""
import sys, json, os, subprocess
import numpy as np
from faster_whisper import WhisperModel

SR, GAP, MAXLEN = 16000, 1.5, 28.0
FF = os.environ.get('FFMPEG', 'D:/Tools/ffmpeg/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe')


def load(f):
    raw = subprocess.run([FF, '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0

out = sys.argv[1]; files = sys.argv[2:]
done = set()
if os.path.exists(out):
    for l in open(out, encoding='utf-8'):
        done.add(json.loads(l)['file'])
files = [f for f in files if os.path.basename(f) not in done]
model = WhisperModel(os.environ.get('WHISPER_MODEL', 'large-v3-turbo'), device='cpu', compute_type='int8',
                     cpu_threads=int(os.environ.get('WHISPER_THREADS', '10')), download_root='D:/Tools/whisper/models')
gap = np.zeros(int(GAP * SR), np.float32)


def run(chunk, o):
    parts, spans, t = [], [], 0.0
    for f, a in chunk:
        spans.append((f, t, t + len(a) / SR))
        parts += [a, gap]
        t += len(a) / SR + GAP
    segs, _ = model.transcribe(np.concatenate(parts), language='ja', beam_size=5, vad_filter=True,
                               vad_parameters=dict(min_silence_duration_ms=300), condition_on_previous_text=False)
    rows = {f: [] for f, _, _ in spans}
    for x in segs:
        mid = (x.start + x.end) / 2
        for f, a, b in spans:
            if a - GAP / 2 <= mid < b + GAP / 2:
                rows[f].append(dict(s=round(max(0, x.start - a), 2), e=round(min(b, x.end) - a, 2),
                                    t=x.text.strip(), p=round(x.no_speech_prob, 2)))
                break
    for f, a, b in spans:
        o.write(json.dumps(dict(file=os.path.basename(f), dur=round(b - a, 2), segs=rows[f]), ensure_ascii=False) + '\n')
    o.flush()
    print(os.path.basename(chunk[0][0]), '..', os.path.basename(chunk[-1][0]), len(chunk), flush=True)


with open(out, 'a', encoding='utf-8') as o:
    chunk, length = [], 0.0
    for f in files:
        a = load(f)
        d = len(a) / SR
        if chunk and length + d > MAXLEN:
            run(chunk, o)
            chunk, length = [], 0.0
        chunk.append((f, a))
        length += d + GAP
    if chunk:
        run(chunk, o)
