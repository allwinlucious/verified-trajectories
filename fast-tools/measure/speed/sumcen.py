import re,sys,collections
r=collections.OrderedDict()
for l in open(sys.argv[1]):
    m=re.match(r"(\S+)\s+(jerk|none) (\d)\s+(\d+) asked\s+(\d+) refused",l)
    if not m: print("??",l[:200].strip()); continue
    k=(m[1],m[2],int(m[3])); a=r.setdefault(k,[0,0,0,0,0,0,0,0,0,"",0.])
    a[0]+=int(m[4]); a[1]+=int(m[5])
    b=re.search(r"both refuse (\d+)",l); a[2]+=int(b[1]) if b else 0
    b=re.search(r"lands not (\d+) \(worst v (\S+) p (\S+)\) over (\d+) \((\S+)\) negative (\d+)",l)
    if b: a[3]+=int(b[1])+int(b[4])+int(b[6]); a[4]=max(a[4],float(b[2]),float(b[3])); a[5]=max(a[5],float(b[5]))
    b=re.search(r"longer (\d+) \(worst \+(\S+?)\) shorter (\d+)",l)
    if b: a[6]+=int(b[1]); a[7]+=int(b[3]); a[10]=max(a[10],float(b[2]))
    c=re.search(r"refused \S+ %\s+(.*?)\s*(\(both|\|\|)",l); a[9]+=(" "+c[1]) if c and c[1] else ""
for k,a in sorted(r.items(),key=lambda x:(list(r).index(x[0]))): print("| %s | %s | %d | %d | %d%s | %d | %.3f | %d | %.2g | %d |"%(k[0],"yes" if k[1]=="jerk" else "no",k[2],a[0],a[1],a[9],a[3],a[4],a[6],a[10],a[7]))
print(sum(a[0] for a in r.values()),"asked",sum(a[1] for a in r.values()),"refused",sum(a[3] for a in r.values()),"bad")
