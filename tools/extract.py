import sys,os
img,lst,out=sys.argv[1],sys.argv[2],sys.argv[3]
f=open(img,'rb')
for line in open(lst,encoding='latin1'):
    p=line.split()
    if len(p)!=3 or not p[0].isdigit(): continue
    lba,sz,name=int(p[0]),int(p[1]),p[2]
    if name.endswith('.AVI') or name.startswith('/ADPCM') or name.startswith('/V_TONE'): continue
    d=bytearray()
    for i in range((sz+2047)//2048):
        f.seek((lba+i)*2352+16); d+=f.read(2048)
    path=os.path.join(out,name.lstrip('/'))
    os.makedirs(os.path.dirname(path),exist_ok=True)
    open(path,'wb').write(d[:sz])
