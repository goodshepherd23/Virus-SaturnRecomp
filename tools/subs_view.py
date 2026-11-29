"""Print Whisper transcripts of movies, dropping the usual hallucinations on music/silence.
Usage: subs_view.py movies.jsonl [names...]"""
import json, sys, re
HALLU = re.compile(r'^(ご視聴ありがとうございました|ありがとうございました|それではまた|BGM|はい|おやすみなさい|字幕.*|チャンネル登録.*|お疲れ様でした|では、また|また会いましょう)[。!！]*$')


def speech(segs):
    return [s for s in segs if not HALLU.match(s['t']) and s['p'] < 0.6]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    want = set(sys.argv[2:])
    for l in open(sys.argv[1], encoding='utf-8'):
        d = json.loads(l)
        if want and d['file'] not in want:
            continue
        sp = speech(d['segs'])
        if not sp:
            continue
        print(f"== {d['file']} ({d['dur']}s)")
        for s in sp:
            print(f"  {s['s']:7.2f}-{s['e']:7.2f} p{s['p']:.2f} {s['t']}")
