import struct,sys
def fonts(path):
    d=open(path,'rb').read(); ne=struct.unpack('<I',d[0x3c:0x40])[0]
    rt=ne+struct.unpack('<H',d[ne+0x24:ne+0x26])[0]; shift=struct.unpack('<H',d[rt:rt+2])[0]; p=rt+2
    while True:
        t,n=struct.unpack('<HH',d[p:p+4]); p+=8
        if t==0: break
        for i in range(n):
            off,ln=struct.unpack('<HH',d[p:p+4]); p+=12
            if t==0x8008: yield d[off<<shift:(off<<shift)+(ln<<shift)]
def glyphs(f):
    ver=struct.unpack('<H',f[0:2])[0]; h=struct.unpack('<H',f[88:90])[0]
    first,last=f[95],f[96]; tbl=118 if ver==0x200 else 148; es=4 if ver==0x200 else 6
    g={}
    for c in range(first,last+1):
        e=f[tbl+(c-first)*es:tbl+(c-first+1)*es]
        w=struct.unpack('<H',e[:2])[0]; off=struct.unpack('<H',e[2:4])[0] if es==4 else struct.unpack('<I',e[2:6])[0]
        rows=[]
        for y in range(h):
            r=0
            for b in range((w+7)//8): r=(r<<8)|f[off+b*h+y]
            rows.append((r,(w+7)//8*8))
        g[chr(c)]=(w,rows)
    return h,g
if __name__=='__main__':
    for fn in sys.argv[1:]:
        for f in fonts(fn):
            h,g=glyphs(f); print(fn.split('/')[-1],'h',h,'w(A)',g['A'][0], f[0x6:0x8])
