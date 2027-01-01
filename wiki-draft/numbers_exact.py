"""Exact arithmetic for the slide. Run in the py service from the repository root."""
from fractions import Fraction as F
from math import isqrt


def root(q):
    q = F(q)
    z = F(isqrt(q.numerator), isqrt(q.denominator))
    assert z*z == q
    return z


def tau(x, e):
    # A = 1. Inputs are magnitudes.
    return x + e if x >= e else 2*root(x*e)


def trip(d, start, peak, end, e):
    up, down = tau(abs(peak-start), e), tau(abs(peak-end), e)
    left, right = F(start+peak, 2)*up, F(end+peak, 2)*down
    mid = d-left-right
    cruise = F(mid, peak)
    assert cruise >= 0
    return (up, cruise, down), (left, mid, right), up+cruise+down


def advance(state, j, t):
    p, v, a = state
    t = F(t)
    return p+v*t+a*t*t/2+j*t**3/6, v+a*t+j*t*t/2, a+j*t


ramp = F(1, 1)  # A/J
hold = 3-ramp   # velocity gain left after the two ramps, divided by A
cruise = trip(15, 0, 3, 0, 1)[0][1]
phases = [(1, ramp), (0, hold), (-1, ramp), (0, cruise),
          (-1, ramp), (0, hold), (1, ramp)]


def slide(t):
    state = (0, 0, 0)
    for j, length in phases:
        state = advance(state, j, min(t, length))
        t -= min(t, length)
    return state


if __name__ == "__main__":
    for e in (0, 1):
        for start, end in [(0, 0), (1, 2)]:
            print("15 m, e, ends, times, areas, total", e, start, end, trip(15, start, 3, end, e))
    print("gates", [advance((0, 0, 1), 0, t)[:2] for t in (1, 2)])
    assert sum(length for _, length in phases) == trip(15, 0, 3, 0, 1)[2]
    assert slide(9) == (15, 0, 0)
    for i in range(19):
        t = F(i, 2)
        print("clock", t, *slide(t))

    # Chapter 1
    assert 7*3-3**2 == 12 and 8*3-3**2 == 15
    for d in (4, 9):
        peak = root(d)
        print("triangle", d, peak, 2*peak, peak**2/2)
    assert advance((F(9, 2), 3, 0), 0, 1)[0] == F(15, 2)

    # Chapter 2
    assert [(-1+F(t, 2))**2-1 for t in (0, 2, 4)] == [0, -1, 0]
    assert trip(F(13, 2), 1, 3, 2, 0)[0] == (2, 0, 1)
    assert advance((0, 1, -1), 0, 1)[:2] == (F(1, 2), 0)
    assert advance((0, 1, -1), 0, 2)[:2] == (0, -1)
    print("direct, peak squared", F(1+2, 2), 15+F(1+4, 2))

    # Chapter 3
    assert (F(9, 2)+7*3)/10 == F(255, 100)
    assert tau(F(1, 4), 1) == 1
    assert advance((0, 0, 0), 1, F(1, 2))[2] == F(1, 2)
    for e in (0, 1):
        assert trip(15, 1, 3, 2, e)[2] == (F(35, 6), F(19, 3))[e]
        print("ramp, hold, cruise", e, 3-e, trip(15, 0, 3, 0, e)[0][1])

    assert [length for _, length in phases] == [1, 2, 1, 1, 1, 2, 1]
    for i in range(17):
        t = F(i, 4)
        assert slide(t)[1] + slide(4-t)[1] == 3
    assert trip(15, 1, 3, 2, 1)[:2] == ((3, F(4, 3), 2), (6, 4, 5))

    # Chapter 4
    for i in [F(1, 2), F(8, 9), F(1)]:
        cap = i*i/2+2*i
        bound = 2*(i**3/6+i**3+2*i*i+i*(cap+3)/2+i**3/12)+3*i
        assert bound == 6*i+6*i*i+3*i**3 <= 15*i
        assert (bound == 15) == (i == 1)
    assert trip(6, 0, 2, 0, 1)[0] == (3, 0, 3)
    assert trip(12, 0, 3, 0, 1)[0] == (4, 0, 4)
    assert 3*(8-tau(3, 1)) == 12 and 3*(9-tau(3, 1)) == 15
    p, v, a = slide(1)
    assert (v+a*a/2, v-a*a/2) == (1, 0)
    assert 15-p+v*a-a**3/3 == 15 and slide(4) == (6, 3, 0)
    assert tau(F(7, 2), 1) == F(9, 2)
    a0, af = slide(F(3, 4))[2], slide(1)[2]
    mean = (a0+af)/2
    assert (a0-mean, af-mean) == (-F(1, 8), F(1, 8))
    # Cutting off the last second gives a negative final acceleration.
    p8, v8, a8 = slide(8)
    assert 8-a8 == 9 and p8-v8*a8+a8**3/3 == 15
    print("remaining, correction", 15-p, v*a-a**3/3)

    # Chapter 5
    for jerk, square in [(F(3, 8), 9), (F(1, 2), 7), (F(1), 4)]:
        assert 1+3/jerk == square
        assert F(5, 2)-square+3/jerk == F(3, 2)
    for t in range(1, 10):
        w = F(3-t, 2)
        distance = F(5, 2)-w*w
        assert distance-F(3, 2) == F((t-1)*(5-t), 4)
        print("gate lower bound", t, distance)
    assert trip(F(3, 2), 1, -1, 2, 0)[2] == 5
    assert advance((F(1, 2), -1, 1), 0, 1)[:2] == (0, 0)
    assert F(3, 4)*F(1, 2) == F(3, 8)
    assert F(5, 4)*F(3, 2) == F(15, 8)
    for q in (F(1), F(3, 2)):
        d = 4-q-q*q
        assert trip(d, 1, -q, 2, 1)[2] == 5+2*q
        print("trough magnitude, displacement", q, d)
    # For an irrational root, verify coefficients after substituting q=(sqrt(11)-1)/2.
    a, b = F(-1, 2), F(1, 2)  # q = a + b*sqrt(11)
    assert a*a+11*b*b+a == F(5, 2) and 2*a*b+b == 0
    assert (5+2*a, 2*b) == (4, 1)
    assert 3+2*root(1+F(3, 1)) == 7

    # Chapter 6
    for d in (F(0), F(1, 2), F(1), F(3, 2)):
        t = 1+d*d
        state = (0, F(-1, 2), 1)
        for jerk, length in [(0, t-2*d), (-1, d), (1, d)]:
            state = advance(state, jerk, length)
        assert state == (d*d*(1-d)**2/2, F(1, 2), 1)
    for v, distance in [(1, F(15, 16)), (F(3, 2), F(35, 16))]:
        for t in (F(3, 2), F(5, 2), F(7, 2)):
            assert v*t-t*t/4 <= distance <= v*t+t*t/4
    assert 2*root(1) == 2 and F(2, 5)*F(5, 2) == 1
    assert F(2, 5)/F(5, 2) == F(4, 25)
    m = (F(15, 2)+15)/30
    assert m == F(3, 4) and (2*m-1)*slide(F(9, 2))[0] == F(15, 4)
    assert 2*(7-1)+1 == 13
    print("ticks", *(F(3, 4)*n for n in (6, 7, 8)))
    assert F(3, 4)*6 < 5 <= F(3, 4)*7 < F(11, 2) <= F(3, 4)*8

    # Chapter 7
    assert F(11, 4)+F(1, 2) == F(13, 4)
    assert advance((F(131, 24), 3, -1), 1, 1) == (F(65, 8), F(5, 2), 0)
    for z, sign in [(F(3928775, 10**7), -1), (F(3928776, 10**7), 1)]:
        w = F(5, 2)+z*z
        assert sign*((F(5, 2)+w)*z+w*(w+1)/2-F(55, 8)) > 0
        assert F(6940105, 10**6) < F(7, 2)+2*z+w < F(6940115, 10**6)
    first = advance((0, 4, 0), -1, 1)
    back = advance(first, 0, F(1, 2))
    assert first == (F(23, 6), F(7, 2), -1)
    assert back == (F(131, 24), 3, -1) and back[0]-first[0] == F(13, 8)
    assert 15-back[0] == F(229, 24) and back[1]-back[2]**2/2 == F(5, 2)
    assert advance((0, F(25, 8), 0), -1, root(2*F(1, 8)))[1:] == (3, F(-1, 2))
    free = advance((0, 4, -1), 0, 1)
    assert 1+trip(15-free[0], 3, 3, 0, 0)[2] == F(19, 3)
    print("recovery", *first, "then", *back)

    assert 18*F(1, 2)-F(3, 2) == F(15, 2)

    # Chapter 8
    assert F(7000, 2**20) < F(7, 1000)
    assert F(3, 2**45) < F(5, 2**45) < F(3, 2**44)
    assert F(3, 2)/(1+F(1, 2**42)) < F(3, 2)-F(1, 2**43)
    assert F(2**29, 2**43)*F(1, 2**5) == F(1, 2**19)
    assert 2*F(1, 2**7)**3 == F(1, 2**20)
    u = F(1, 2**53)
    k = F(3, 2**43)
    assert 9*k == F(27, 2**43) and F(9, 2**38)+F(1, 2**40) == F(37, 2**40)
    assert 2*u < F(3, 2**49)
    assert F(2)-2*u == F(2**53-1, 2**52)
    for d in (F(27, 2), 14, 15):
        print("position, duration, miss", d, trip(d, 0, 3, 0, 1)[2], 15-d)
    for e, ticks in [(0, 15), (1, 17)]:
        rate = F(3, 2**(43 if e else 48))
        for d in (12, F(27, 2), 14):
            time = trip(d, 0, 3, 0, e)[2]
            allowed = 3 + rate*time
            assert 15-d <= allowed
            assert (2*(15-d) <= allowed) == (d != 12)
            if d == F(27, 2):
                assert time == F(ticks, 2)
        assert trip(12, 0, 3, 0, e)[2] == 7+e
    sixth = F(2**55//6, 2**55)
    assert sixth < F(1, 6) < sixth+F(1, 2**55)
    print("rounded first position", sixth, "budget", 9*k)

    # Chapter 9
    assert slide(F(3, 2)) == (F(13, 24), 1, 1)
    h = F(1, 2)
    assert slide(h) == (F(1, 48), F(1, 8), h)
    assert slide(2*h) == (F(1, 6), h, 1)
    assert 2*h+F(1, 4) == F(5, 4)
    assert 18*h < F(37, 4) <= 19*h and 10*h == 5
    assert 9/h == 18 and slide(8*h) == (6, 3, 0)
    brake = slide(8*h)
    for j, length in phases[4:]:
        brake = advance(brake, j, length)
    assert brake == (12, 0, 0)
    print("stop", *brake, "tick", 8+tau(3, 1)/h, "bound", 3+2)

    # Chapter 10
    assert trip(20988, 0, 3, 0, 1)[2] == 7000
    assert 7*999 < 6999 <= 7000 < 8*999
    for pieces in (90, 900):
        assert pieces*F(9, pieces)**2 == F(81, pieces)
    assert slide(4) == (6, 3, 0) and 4 > 3
    print("fixed at rest, actual, target", 0*9, slide(4)[0], slide(9)[0])
