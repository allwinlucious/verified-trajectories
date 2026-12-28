#!/bin/bash
# prof.sh LIB JOINTS jerk|none CASES: tail, with the share of each function in the slow ones
cd ~/pc-sessions/speed/design; docker run --rm --cpus 2 -e SHOWQ=1 ${TOP:+-e TOP=$TOP} -e ADDR=addr-$3.txt -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "[ tail -nt tail.cpp ] || g++ -std=gnu++17 -O2 -w -I../../include tail.cpp -o tail ./today.so -ldl -Wl,-rpath,/w/build/d; ./tail $1 $2 $3 $4 | grep -E ^.mean\|^slow"
python3 -I - build/d/$1 build/d/addr-$3.txt <<'P'
import subprocess,sys,bisect,collections
y=sorted((int(a[0],16),a[2]) for a in (l.split(None,2) for l in subprocess.run(["nm","-C",sys.argv[1]],capture_output=True,text=True).stdout.splitlines()) if len(a)==3 and a[1] in "tTwW")
k=[a for a,_ in y]; c=collections.Counter(); n=0
for l in open(sys.argv[2]):
    i=bisect.bisect_right(k,int(l,16))-1; c[y[i][1].strip()]+=1; n+=1
for f,m in c.most_common(12): print("  %4.1f %%  %.110s"%(100*m/n,f))
P
