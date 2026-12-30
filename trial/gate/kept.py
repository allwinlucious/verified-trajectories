"""The kept ties for which the trial takes longer than the library, as input of reach, with the library's time: kept.py TRIAL.so FILE"""
import ctypes, sys
sys.path[:0] = ["tests/checks", "trial/judge"]
argv, sys.argv = sys.argv, sys.argv[:1]
import check_fast as c
import known
planner, trial = c.Planner("build/t/f_u4.so"), ctypes.CDLL(argv[1]).trial_plan
trial.restype = ctypes.c_double
trial.argtypes = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_double, ctypes.c_void_p
for asked in known.requests(argv[2], 1):
    code, answers = c.planned(planner, asked)
    x, (j, q) = asked[0], answers[0]
    least = c.lasts(q, c.steps(x, j, q))
    time = trial((known.Given * 1)(known.Given(*x, x[6], x[7])), 1, 0, 0, (known.Answer * 1)())
    if time > c.allowed(least):
        print("kept |", float(least).hex(), "\n", *[float(y).hex() for y in (*x, x[6], x[7])])
