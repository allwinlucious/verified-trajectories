"""Which of the five candidate places each jump that scan.c found lies at."""
import sys, math
from collections import Counter, defaultdict
from decimal import Decimal as D, getcontext
getcontext().prec = 60
def area(l, r, a, y):
    m = r + (a*y if y > a else y*y); g = m - l
    rise = a + g/a if g > a*a else 2*max(g, D(0)).sqrt()
    fall = y + a if y > a else 2*y
    return ((m + l)*rise + (m + r)*fall)/2
def places(state):
    u, b, w, f, v, a, j = map(D, state)
    out = []
    for s in (1, -1):
        U, B, W, F = s*u*j, s*b, s*w*j, s*f
        l, r = U - B*B/2, W - F*F/2
        off = l*B - r*F + (B**3 - F**3)/6      # area asked for = s d j^2 + off
        if r < l or r == l and B < 0: l, r, B, F = r, l, -F, -B
        h2 = B*B - (r - l); hill = B > 0 and h2 > 0
        def put(name, y): out.append((name, s*(area(l, r, a, y) - off)/(j*j), y))
        if not hill or F*F >= h2: 
            if not (hill and F < 0 and F*F < h2): put("first level", -F)
        if hill:
            h = h2.sqrt()
            if F >= h: put("before the pause", -h)
            if -F <= h: put("after the pause", h)
        top = -h2.sqrt() if hill else D(0)
        if F > 0 and -F <= top:
            jn = a*a - (r - l); foot = -jn.sqrt() if jn > 0 else D(0)
            d = a*a/16 - r
            if d >= 0 and r - l + F*F > a*a:
                y = -a/4 - d.sqrt()
                if -F <= y <= min(foot, top): put("turn, held", y)
            n = 4*(l + r)**2 - 3*(r - l)**2
            if r > l and l + r <= 0 and n >= 0 and jn > 0:
                x = (-(2*(l + r) + n.sqrt())/3).sqrt(); y = (x - (r - l)/x)/2
                if max(-F, foot) <= y <= top: put("turn, free", y)
    return out
def main():
    tally, worst, odd = Counter(), defaultdict(float), 0; signs = defaultdict(set)
    for line in sys.stdin:
        x, y, tx, ty, u, b, w, f, v, a, j = map(float, line.split())
        near = []
        for name, e, level in places((u, b, w, f, v, a, j)):
            ulp = D(math.ulp(max(abs(x), abs(y))))
            miss = min(abs(e - D(x)), abs(e - D(y)))/ulp if not D(x) <= e <= D(y) else D(0)
            if miss <= 64: near.append((miss, name))
        name = min(near)[1] if near else "NOWHERE"
        ratio = max(tx, ty)/max(min(tx, ty), 1e-9)
        tally[name] += 1; worst[name] = max(worst[name], ratio)
        sg = lambda q: (q > 0) - (q < 0)
        signs[name].add((sg(b), sg(f), sg(w - u), ty > tx))
        if not near and odd < 8: odd += 1; print("nowhere:", line.strip())
    for n, c in tally.most_common(): print(f"{c:8} {n:18} sign cases {len(signs[n]):3}  longest detour {worst[n]:.4g} times")
main()
