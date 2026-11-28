import sys,os,re
# runs of >=4 SJIS double-byte chars (hiragana/katakana/kanji/punct)
pat=re.compile(rb'(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){4,}')
res=[]
for fn in sorted(os.listdir(sys.argv[1])):
    p=os.path.join(sys.argv[1],fn)
    if os.path.isdir(p): continue
    d=open(p,'rb').read(); n=0; ex=''
    for m in pat.finditer(d):
        try: s=m.group().decode('shift_jis')
        except: continue
        if sum(1 for c in s if '぀'<=c<='ヿ')>=2:
            n+=len(s); ex=ex or s[:30]
    if n: res.append((n,fn,ex))
for n,fn,ex in sorted(res,reverse=True): print(f"{n:7d} {fn:14s} {ex}")
