"""Like transcribe.py but without voice-activity filtering and with word timestamps, for a careful
second pass on the files that need subtitles. Usage: transcribe_full.py out.jsonl file..."""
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
                     cpu_threads=int(os.environ.get('WHISPER_THREADS', '6')), download_root='D:/Tools/whisper/models')
with open(out, 'a', encoding='utf-8') as o:
    for f in files:
        name = os.path.basename(f)
        if name in done:
            continue
        segs, info = model.transcribe(load(f), language='ja', beam_size=5, vad_filter=False, word_timestamps=True,
                                      condition_on_previous_text=False)
        rows = []
        for x in segs:
            w = x.words or []
            rows.append(dict(s=round(w[0].start if w else x.start, 2), e=round(w[-1].end if w else x.end, 2),
                             t=x.text.strip(), p=round(x.no_speech_prob, 2)))
        o.write(json.dumps(dict(file=name, dur=round(info.duration, 2), segs=rows), ensure_ascii=False) + '\n')
        o.flush()
        print(name, len(rows), flush=True)
