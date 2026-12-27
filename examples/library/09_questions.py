"""Questions about a motion that first goes the wrong way: how far does it go, and when is it at a position?"""
import motion

move = motion.plan(current=(0, 1, 0), target=(-0.1, 0, 0), v_max=1, a_max=2, j_max=10)
extrema = move.extrema()
print(f"between {extrema.least:.3f} m and {extrema.greatest:.3f} m, which it reaches after {extrema.greatest_at:.3f} s")
first = move.first_time_at(0.2)
again = move.first_time_at(0.2, after=extrema.greatest_at)
print(f"at 0.2 m after {first:.3f} s and after {again:.3f} s")
print("at 1 m:", "never" if move.first_time_at(1) is None else "reached")
