# dis.py SO SYMBOL [LENGTH]: the machine code behind an exported jump
import subprocess,sys,struct
so,sym=sys.argv[1:3];n=int(sys.argv[3]) if len(sys.argv)>3 else 400
d=open(so,'rb').read()
a=[l.split() for l in subprocess.run(['nm','-D',so],capture_output=True,text=True).stdout.split('\n') if l.endswith(' '+sym)][0]
v=int(a[0],16)
ph=[l.split() for l in subprocess.run(['readelf','-lW',so],capture_output=True,text=True).stdout.split('\n') if ' LOAD ' in l]
seg=[(int(p[1],16),int(p[2],16),int(p[4],16)) for p in ph]
off=lambda x:next(o+x-w for o,w,s in seg if w<=x<w+s)
w=v+7+5
q=struct.unpack('<q',d[off(w):off(w)+8])[0]
t=(w+q)&0xffffffffffffffff
while d[off(t)]==0xe9: t+=5+struct.unpack('<i',d[off(t)+1:off(t)+5])[0]
b=d[off(t):off(t)+n];open('/tmp/x.bin','wb').write(b)
print(hex(t));print(subprocess.run(['objdump','-D','-b','binary','-mi386:x86-64','--no-show-raw-insn','/tmp/x.bin'],capture_output=True,text=True).stdout)
