"""Tests that the shared library gives the same bits again: on many threads at once, in shuffled order.

    docker compose run --rm rattle python3 tests/checks/check_repeat.py

The library is loaded from MOTION_LIBRARY, or build/libmotion.so. Each job is one sequence of C calls from
fixed inputs: a plan with its duration and samples, plans of several joints, a stop, a run of the controller
with a change of target and a protective stop, and calls with arbitrary bit patterns. Among the plans are small
moves under limits near 1e9 and changes down to 5e-324, infinite and zero limits, limits that differ by direction,
and groups with and without a jerk limit together, with a wished duration and in whole cycles. A job returns every byte
that the library wrote, and every result code. The jobs run once on one thread, and then on several threads at
the same time, each thread in its own order. Any byte that differs is a failure. So is a run in which no two
jobs were under way at the same time, since it tested no threads, and a kind of job in which no job had every
call succeed (for a controller job: the start, every update, the stop and the release). (ctypes gives up Python's lock for each C
call, so the calls of different threads do run at the same time; the count is of jobs, which is what Python
can see.)

Then every field that is documented as not read ("What is accepted" in spec/motion.md) gets other bits, NaN among them, and the
answers have to be the same bytes: for one joint, for several and in both control loops, also next to 7000 s.

This is the test of "the same bits again" in spec/motion.md. It runs one binary on one
machine in one floating-point environment; it says nothing about another of any of those.
"""
import ctypes
import itertools
import math
import random
import struct
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_library  # noqa: E402  (it adds python/ to the path)
import check_joint_modes  # noqa: E402
import motion  # noqa: E402
from motion import controller as online  # noqa: E402
from motion import joints_controller as several  # noqa: E402

THREADS = 12
ROUNDS = 10
PER_KIND = 8  # plans for each kind of check_library's cases
SAMPLES = 9
PATTERN = 0xA5  # what an output holds before a call, so that the bytes show what a call left alone


def room(kind):
    """An output of the C type `kind`, filled with the pattern."""
    out = kind()
    ctypes.memset(ctypes.byref(out), PATTERN, ctypes.sizeof(out))
    return out


class Record:
    """What a job collects: every result code, and every byte the library wrote or left alone."""

    def __init__(self):
        self.codes, self.parts = [], []

    def call(self, result, *outputs):
        self.codes.append(result)
        self.parts.append(struct.pack("<I", result))
        self.parts.extend(bytes(out) for out in outputs)
        return result

    def done(self):
        return b"".join(self.parts), tuple(self.codes)


def request(c):
    """The C input of a case of check_library, with the defaults of motion.plan."""
    return motion._request(**{"j_max": math.inf, "control": "position", **c})


def plan_job(library, c):
    """motion_check and motion_plan, then motion_duration, motion_sample and motion_jerk at fixed times."""
    def run():
        record = Record()
        reason = room(motion._Reason)
        record.call(library.motion_check(ctypes.byref(request(c)), ctypes.byref(reason)), reason)
        raw = room(motion._Trajectory)
        if record.call(library.motion_plan(ctypes.byref(request(c)), ctypes.byref(raw)), raw) == 0:
            seconds = room(ctypes.c_double)
            record.call(library.motion_duration(ctypes.byref(raw), ctypes.byref(seconds)), seconds)
            for i in range(SAMPLES):
                state = room(motion._State)
                t = seconds.value * i / (SAMPLES - 2)  # the last one is after the end
                record.call(library.motion_sample(ctypes.byref(raw), t, ctypes.byref(state)), state)
                jerk = room(ctypes.c_double)
                record.call(library.motion_jerk(ctypes.byref(raw), t, ctypes.byref(jerk)), jerk)
        return record.done()
    return run


def axes_job(library, m, line):
    def run():
        record = Record()
        count = len(m["start"])
        axes = (motion._Axis * count)(*(motion._Axis(p0, pf, motion._Limits(v, a, j)) for p0, pf, v, a, j in
                                        zip(m["start"], m["target"], m["v_max"], m["a_max"], m["j_max"])))
        raw = room(motion._Trajectory * count)
        record.call(library.motion_plan_axes(axes, count, line, raw, count), raw)
        reason, times = room(motion._Reason), room(ctypes.c_double * count)
        record.call(library.motion_check_axes(axes, count, line, ctypes.byref(reason)), reason)
        record.call(library.motion_shortest_times(axes, count, times, count), times)
        return record.done()
    return run


def joints_job(library, joints, *settings):
    """motion_plan_joints for the joints of check_joint_modes, with the place that an error names."""
    def run():
        record = Record()
        count, request = len(joints), motion._requests(joints)
        raw, cycles, place = room(motion._Move * count), room(ctypes.c_uint64), room(ctypes.c_uint32)
        record.call(library.motion_plan_joints(request, count, ctypes.byref(motion._Settings(*settings)), raw, count,
                                               ctypes.byref(cycles), ctypes.byref(place)), raw, cycles, place)
        for move in raw:
            state, seconds = room(motion._State), room(ctypes.c_double)
            record.call(library.motion_move_duration(ctypes.byref(move), ctypes.byref(seconds)), seconds)
            record.call(library.motion_move_sample(ctypes.byref(move), 0.3, ctypes.byref(state)), state)
        return record.done()
    return run


def moves_job(library, joints, *settings):
    """All joints of a plan in one call of motion_moves_sample, or None if the library is from before this function."""
    def run():
        if not hasattr(library, "motion_moves_sample"):
            return None
        sample = library.motion_moves_sample
        sample.restype = ctypes.c_uint32
        sample.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_void_p, ctypes.c_size_t]
        record = Record()
        count = len(joints)
        raw = room(motion._Move * count)
        library.motion_plan_joints(motion._requests(joints), count, ctypes.byref(motion._Settings(*settings)), raw, count, None, None)
        for t in (0.0, 0.3, 1e9):
            states = room(motion._State * count)
            record.call(sample(raw, count, t, states, count), states)
        return record.done()
    return run


def stop_job(library, state, limits):
    def run():
        record = Record()
        raw = room(motion._Trajectory)
        record.call(library.motion_stop(ctypes.byref(motion._State(*state)), ctypes.byref(motion._Limits(*limits)),
                                        ctypes.byref(raw)), raw)
        return record.done()
    return run


def controller_job(library, c, cycle, changed, stop_limits):
    """A loop that passes the commanded state back, changes the target, stops, releases and goes on.

    After every call it records the result code, the output and all of the controller's memory.
    """
    def run():
        record = Record()
        memory = room(online._Controller)
        record.call(library.motion_controller_init_0_2(ctypes.byref(memory), cycle), memory)
        state = c["current"]
        for k in range(40):
            arguments = dict(c, current=state)
            if k >= 12:
                arguments["target"] = changed
            if k == 20:
                limits = motion._Limits(*stop_limits)
                record.call(library.motion_controller_stop(ctypes.byref(memory), ctypes.byref(limits)), memory)
            if k == 30:
                record.call(library.motion_controller_release(ctypes.byref(memory)), memory)
            out = room(online._Output)
            result = record.call(library.motion_controller_update(
                ctypes.byref(memory), ctypes.byref(request(arguments)), ctypes.byref(out)), out, memory)
            if result == 0:
                state = (out.state.p, out.state.v, out.state.a)
        return record.done()
    return run


def joint_loop_job(library, joints, cycle, target):
    """The loop for several joints: a new target for one joint, a stop of all and a release. It records as controller_job does."""
    def run():
        record = Record()
        count = len(joints)
        head, places, place = room(several._Head), room(several._Place * count), room(ctypes.c_uint32)
        memory = ctypes.byref(head), places, count
        record.call(library.motion_joints_controller_init(*memory, cycle), head, places)
        now = list(joints)
        for k in range(30):
            if k == 10:
                now[-1] = now[-1]._replace(target=target)
            if k == 18:
                limits = (motion._Limits * count)(*[motion._Limits(1.0, 100.0, 1000.0)] * count)
                record.call(library.motion_joints_controller_stop(*memory, limits, count, ctypes.byref(place)), head, places, place)
            if k == 26:
                record.call(library.motion_joints_controller_release(ctypes.byref(head)), head)
            out, flags = room(online._Output * count), room(several._Flags)
            result = record.call(library.motion_joints_controller_update(
                *memory, motion._requests(now), count, None, out, count, ctypes.byref(flags), ctypes.byref(place)),
                out, flags, head, places, place)
            if result == 0:
                now = [joint._replace(current=(one.state.p, one.state.v, one.state.a)) for joint, one in zip(now, out)]
        return record.done()
    return run


def words_job(library, words):
    """Calls with arbitrary bits in every field: most are refused, and a refusal leaves its output alone."""
    def run():
        record = Record()
        numbers = struct.unpack("<9d", struct.pack("<9Q", *words[:9]))
        made = motion._Input(words[9] % 3, motion._State(*numbers[0:3]), motion._State(*numbers[3:6]),
                             motion._Limits(*numbers[6:9]))
        raw = room(motion._Trajectory)
        record.call(library.motion_plan(ctypes.byref(made), ctypes.byref(raw)), raw)
        forged = motion._Trajectory(words[10] % 9, words[11] % 3, (ctypes.c_uint64 * 13)(*words[12:25]))
        state, seconds = room(motion._State), room(ctypes.c_double)
        record.call(library.motion_sample(ctypes.byref(forged), numbers[0], ctypes.byref(state)), state)
        record.call(library.motion_duration(ctypes.byref(forged), ctypes.byref(seconds)), seconds)
        return record.done()
    return run


def jobs(library):
    """(name, job): every public C function, with inputs that are answered and inputs that are refused."""
    rng = random.Random(20261224)
    out = []
    seen = {}
    for name, kind, c in check_library.cases():
        seen[kind] = seen.get(kind, 0) + 1
        if seen[kind] > PER_KIND:
            continue
        out.append((f"plan {name}", plan_job(library, c)))
        if seen[kind] <= 2:
            v, a, j = c["v_max"], c["a_max"], c["j_max"]
            changed = (c["target"][0] * 0.5 + 0.25, 0.0, 0.0)
            out.append((f"controller {name}", controller_job(library, c, 2.0 ** -6, changed, (v, 2 * a, j))))
            out.append((f"stop {name}", stop_job(library, (0.5, 0.25 * v, 0.0), (v, a, j))))
    # Small moves under limits near the top of the range, and changes down to the smallest number:
    # where the float guesses of the solvers are poorest and the exact searches longest.
    huge = 999999999.0
    small = (5e-324, 2.2250738585072014e-308, 1e-300, 1e-30, 1e-9, 1e-6)
    for i, d in enumerate(small):
        for limits in ((huge, huge, huge), (huge, huge, math.inf), (1e-6, huge, 1e-6), (huge, 1e-6, huge)):
            v, a, j = limits
            tag = f"{d} under {v}, {a}, {j}"
            slow = min(d, v)
            out.append((f"small rest {tag}", plan_job(library, dict(
                current=(0.0, 0.0, 0.0), target=(d, 0.0, 0.0), v_max=v, a_max=a, j_max=j, control="position"))))
            out.append((f"small moving {tag}", plan_job(library, dict(
                current=(1e9, slow, 0.0), target=(1e9 + d, -slow, 0.0), v_max=v, a_max=a, j_max=j,
                control="position"))))
            out.append((f"small speed {tag}", plan_job(library, dict(
                current=(0.0, 0.0, 0.0), target=(0.0, slow, 0.0), v_max=v, a_max=a, j_max=j, control="velocity"))))
            if i % 3 == 0:
                c = dict(current=(0.0, 0.0, 0.0), target=(d, 0.0, 0.0), v_max=v, a_max=a, j_max=j, control="position")
                out.append((f"controller small {tag}", controller_job(library, c, 2.0 ** -10, (-d, 0.0, 0.0), limits)))
                out.append((f"stop small {tag}", stop_job(library, (1e9, slow, 0.0), limits)))
    # Infinite and zero limits: each combination in a plan, and each one alone in a loop and a stop.
    rest = (0.0, 0.0, 0.0)
    some = itertools.product((math.inf, 0.0, 1.0), repeat=3)
    for v, a, j in ((v, a, j) for v, a, j in some if (v, a, j) != (1.0, 1.0, 1.0)):
        for control, current, target in (("position", rest, (1.0, 0.0, 0.0)), ("position", (0.0, 0.5, 0.0), (1.0, 0.5, 0.0)),
                                         ("velocity", rest, (0.0, 0.5, 0.0)), ("velocity", (0.0, 0.0, 0.5), (0.0, 1.0, 0.5))):
            c = dict(current=current, target=target, v_max=v, a_max=a, j_max=j, control=control)
            tag = f"{control} {current} under {v}, {a}, {j}"
            out.append((f"open {tag}", plan_job(library, c)))
            if control == "position" and (v, a, j).count(1.0) == 2:  # one such limit
                out.append((f"controller open {tag}", controller_job(library, c, 2.0 ** -6, (0.5, 0.0, 0.0), (v, a, j))))
                out.append((f"stop open {tag}", stop_job(library, (0.0, 0.5, 0.0), (v, a, j))))
    for i, (c, _) in enumerate(check_library.refusals()):
        out.append((f"refusal {i}", plan_job(library, c)))
    for i in range(6):
        count = (1, 3, 7, 32, 32, 0)[i]
        m = dict(start=[rng.uniform(-5, 5) for _ in range(count)], target=[rng.uniform(-5, 5) for _ in range(count)],
                 v_max=[check_library.between(rng, 0.1, 20) for _ in range(count)],
                 a_max=[check_library.between(rng, 0.1, 50) for _ in range(count)],
                 j_max=[check_library.between(rng, 1, 500) for _ in range(count)])
        for line in (0, 1):
            out.append((f"axes {i} line {line}", axes_job(library, m, line)))
    for i, joints in enumerate(itertools.chain(check_joint_modes.FIXED, check_joint_modes.calls(rng, 60))):
        out.append((f"joints {i}", joints_job(library, joints)))
        out.append((f"moves {i}", moves_job(library, joints)))
        if not isinstance(check_joint_modes.expected(joints), set) and i % 3 == 0:
            out.append((f"loop {i}", joint_loop_job(library, joints, 2.0 ** -7, (0.25, 0.0, 0.0))))
    for i in range(40):
        out.append((f"words {i}", words_job(library, [rng.getrandbits(64) for _ in range(25)])))
    return out + ordinary(library)


def drawn(rng, jerk, sided, start):
    """The state, the target and the limits of one joint. `start` is "rest", "moving", or "outside" for one past its speed limit."""
    v, a, j = rng.uniform(0.5, 3), rng.uniform(1, 10), rng.uniform(5, 100) if jerk else math.inf
    speed = {"rest": 0.0, "moving": rng.uniform(0.1, 0.8), "outside": rng.uniform(1.05, 1.6)}[start] * v * rng.choice((-1, 1))
    lower = (-rng.uniform(0.4, 1) * v, -rng.uniform(0.4, 1) * a) if sided else (None, None)
    if sided:
        speed *= 0.4
    turn = rng.uniform(-0.3, 0.3) * a if jerk and start == "moving" and not sided else 0.0
    return dict(current=(rng.uniform(-2, 2), speed, turn), target=(rng.uniform(-9, 9), 0.0, 0.0), v_max=v, a_max=a, j_max=j,
                v_min=lower[0], a_min=lower[1])


def ordinary(library):
    """Requests in units of a machine: stops, one joint whose limits differ by direction, and groups, each with its own settings and loop."""
    rng = random.Random(342)
    out = []
    for jerk, sided, start in itertools.product((True, False), (False, True), ("rest", "moving", "outside")):
        if sided and (start == "outside" or not jerk):  # both are refused (chapter 2 of spec/motion.md)
            continue
        tag = f"{'jerk' if jerk else 'no jerk'} {'sided' if sided else 'even'} {start}"
        for i in range(6):
            c = drawn(rng, jerk, sided, start)
            limits = tuple(x or 0.0 for x in (c["v_max"], c["a_max"], c["j_max"], c["v_min"], c["a_min"]))
            out.append((f"halt {tag} {i}", stop_job(library, c["current"], limits)))
            if sided:
                out.append((f"sided {tag} {i}", plan_job(library, dict(c, control=("position", "velocity")[i % 2]))))
                if i < 2:
                    out.append((f"sided loop {tag} {i}", controller_job(library, dict(c, control="position"), 2.0 ** -6, (0.5, 0.0, 0.0), limits)))
    # The joints of a group: which have a jerk limit, which have limits that differ by direction, and how the first one starts.
    kinds = {"jerk": (lambda n: True, lambda n: False), "no jerk": (lambda n: False, lambda n: False),
             "both": (lambda n: n % 2 == 0, lambda n: False), "sided": (lambda n: n % 2 == 0 or n == 1, lambda n: n == 1)}
    for (kind, (jerk, sided)), count, start in itertools.product(kinds.items(), (2, 7), ("rest", "moving", "outside")):
        for i, settings in enumerate(((0.0, 0.0), (20.0, 0.0), (0.0, 2.0 ** -7), (20.0, 2.0 ** -7))):
            joints = [motion.Joint(**drawn(rng, jerk(n), sided(n), "moving" if start == "outside" and n else start)) for n in range(count)]
            out.append((f"group {kind} {count} {start} {i}", joints_job(library, joints, *settings)))
            if i == 0:
                out.append((f"group loop {kind} {count} {start}", joint_loop_job(library, joints, 2.0 ** -7, (0.25, 0.0, 0.0))))
    return out


def repeat(todo, threads=THREADS, rounds=ROUNDS, seed=1):
    """Runs the jobs once, then on `threads` threads in shuffled orders.

    A job returns (bytes, result codes). Returns (failures, overlaps, what each job returned when it ran alone).
    """
    todo = list(todo)
    names = [name for name, _ in todo]
    if not todo:
        return ["no jobs"], 0, {}
    if len(set(names)) != len(names):
        return [f"duplicate job: {name}" for name in sorted(set(n for n in names if names.count(n) > 1))], 0, {}
    if threads < 2:
        return ["fewer than two threads"], 0, {}
    first = {}
    failures = []
    for name, job in todo:
        first[name] = job()
        if not first[name][0]:
            failures.append(f"{name}: returned no bytes")
        elif not first[name][1]:
            failures.append(f"{name}: returned no result code")
        elif job() != first[name]:
            failures.append(f"{name}: differs when called twice in a row")
    lock = threading.Lock()
    inside = [0]
    overlaps = [0]
    barrier = threading.Barrier(threads)

    def work(index):
        rng = random.Random(seed * 1000 + index)
        try:
            barrier.wait()
            for round_ in range(rounds):
                order = list(todo)
                rng.shuffle(order)
                for position, (name, job) in enumerate(order):
                    # Both counters change under the lock: a lost update would leave `inside` wrong for good.
                    with lock:
                        inside[0] += 1
                        if inside[0] > 1:
                            overlaps[0] += 1
                    try:
                        again = job()
                    finally:
                        with lock:
                            inside[0] -= 1
                    if again != first[name]:
                        at = next((i for i, (x, y) in enumerate(zip(again[0], first[name][0])) if x != y),
                                  min(len(again[0]), len(first[name][0])))
                        with lock:
                            failures.append(f"{name}: differs on thread {index}, round {round_}, as its job "
                                            f"number {position}, from byte {at}")
        except Exception as error:  # a thread that dies must not pass
            with lock:
                failures.append(f"thread {index}: {type(error).__name__}: {error}")

    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-5)
    try:
        workers = [threading.Thread(target=work, args=(i,)) for i in range(threads)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
    finally:
        sys.setswitchinterval(old)
    if inside[0] != 0:
        failures.append(f"the count of jobs under way ended at {inside[0]}, not 0")
    if overlaps[0] == 0:
        failures.append("no two jobs were under way at the same time: nothing was tested on threads")
    return failures, overlaps[0], first


# ---- Fields that are not read

JUNK = (0x7FF8000000000000, 0xFFF0000000000001, 0x7FF0000000000000, 0xFFF0000000000000, 0x8000000000000000, 1,
        *(struct.unpack("<Q", struct.pack("<d", x))[0] for x in (1.0, -1.0, 1e-3, 1e300)))
TIMINGS = ((0.0, 0.0), (0.7, 0.0), (0.0, 2.0 ** -7), (0.7, 2.0 ** -7))
OFF, LINE = motion._MODES["off"], motion._MODES["line"]


def not_read(made, beside=True):
    """(part, field) of a C input or joint for every number that is not read. `beside`: other joints of its list are on a line."""
    mode = getattr(made, "mode", None)
    if mode == OFF:
        return [(part, name) for part in ("target", "limits") for name, _ in getattr(made, part)._fields_]
    out = [("current", "a")] if made.limits.j_max == math.inf and not (mode == LINE and beside) else []
    return out + ([("target", "p"), ("limits", "v_max"), ("limits", "v_min")] if made.control == 1 else [])


def fill(rng, part, name):
    """Puts other bits into a number of a C struct, as a word: a Python float could lose those of a NaN."""
    word = rng.choice(JUNK) if rng.random() < 0.8 else rng.getrandbits(64)
    ctypes.c_uint64.from_buffer(part, getattr(type(part), name).offset).value = word


def junk(rng, made):
    """The same C input, or array of joints, with other bits in what is not read. Without `rng` it is as it was."""
    made = type(made).from_buffer_copy(made)
    joints = made if isinstance(made, ctypes.Array) else [made]
    beside = sum(getattr(one, "mode", None) == LINE for one in joints) > 1
    for one in joints:
        for part, name in not_read(one, beside) if rng else ():
            fill(rng, getattr(one, part), name)
    return made


def one_answer(library, made, rng):
    """(bytes, result codes, whether there is a plan, whether every call of the loops succeeded): what `check`, `plan`, `replan`, `stop` and the loop, with a timing and a stop, answer for one joint."""
    record = Record()

    def ask():
        return ctypes.byref(junk(rng, made))
    reason, raw, seconds = room(motion._Reason), room(motion._Trajectory), room(ctypes.c_double)
    record.call(library.motion_check(ask(), ctypes.byref(reason)), reason)
    planned = record.call(library.motion_plan(ask(), ctypes.byref(raw)), raw) == 0
    if planned:
        record.call(library.motion_duration(ctypes.byref(raw), ctypes.byref(seconds)), seconds)
        held, state = motion._Held(junk(rng, made), raw), room(motion._State)
        record.call(library.motion_sample(ctypes.byref(raw), 2.0 ** -5, ctypes.byref(state)), state)
        later = type(made).from_buffer_copy(made)
        later.current = state
        record.call(library.motion_replan(ctypes.byref(held), 4, 2.0 ** -7, ctypes.byref(junk(rng, later))), held.trajectory)
    limits = motion._Limits(1.0, 1.0, made.limits.j_max)
    state, raw = motion._State(0.0, 0.5, 0.0), room(motion._Trajectory)
    if rng and made.limits.j_max == math.inf:
        fill(rng, state, "a")
    record.call(library.motion_stop(ctypes.byref(state), ctypes.byref(limits), ctypes.byref(raw)), raw)
    loops = len(record.codes)
    for least, whole in ((0.0, 0), (0.7, 1)):
        memory, now = online._Controller(), type(made).from_buffer_copy(made)
        record.call(library.motion_controller_init_0_2(ctypes.byref(memory), 2.0 ** -7))
        for k in range(12):
            if k == 9:
                record.call(library.motion_controller_stop(ctypes.byref(memory), ctypes.byref(limits)), memory.place[0].now.motion)
            out, timing, asked = room(online._Output), online._Timing(least, whole), junk(rng, now)
            if rng and memory.head.mode == online._STOPPING:  # then nothing is read
                ctypes.memmove(ctypes.byref(asked), rng.randbytes(ctypes.sizeof(asked)), ctypes.sizeof(asked))
                timing = online._Timing(math.nan, rng.getrandbits(64))
            code = library.motion_controller_update_timed(ctypes.byref(memory), ctypes.byref(asked), ctypes.byref(timing), ctypes.byref(out))
            if record.call(code, out, memory.place[0].now.motion) == 0 and memory.head.mode != online._STOPPING:
                now.current = out.state
    return *record.done(), planned, not any(record.codes[loops:])


def several_answers(library, made, rng):
    """The same for `plan_joints` and the loop for several joints, with and without a timing."""
    record, count, plans, loops = Record(), len(made), [], []
    for least, cycle in TIMINGS:
        raw, cycles, place = room(motion._Move * count), room(ctypes.c_uint64), room(ctypes.c_uint32)
        settings, alone = motion._Settings(least, cycle), motion._Settings(least, cycle)
        if rng and all(one.mode in (OFF, motion._MODES["independent"]) for one in made):  # no group
            fill(rng, alone, "min_duration")
            fill(rng, alone, "cycle")
        plans.append(record.call(library.motion_plan_joints(junk(rng, made), count, ctypes.byref(alone), raw, count, ctypes.byref(cycles),
                                                            ctypes.byref(place)), raw, cycles, place))
        first = len(record.codes)
        head, places, place = several._Head(), (several._Place * count)(), room(ctypes.c_uint32)
        memory, now = (ctypes.byref(head), places, count), type(made).from_buffer_copy(made)
        record.call(library.motion_joints_controller_init(*memory, 2.0 ** -7))
        for k in range(9):
            if k == 6:
                limits = (motion._Limits * count)(*[motion._Limits(1.0, 100.0, one.limits.j_max if one.mode != OFF else 1.0) for one in made])
                record.call(library.motion_joints_controller_stop(*memory, limits, count, ctypes.byref(place)), place)
            out, flags, asked = room(online._Output * count), room(several._Flags), junk(rng, now)
            if rng and head.mode == online._STOPPING:
                ctypes.memmove(asked, rng.randbytes(ctypes.sizeof(asked)), ctypes.sizeof(asked))
                settings = motion._Settings(math.nan, math.nan)
            code = library.motion_joints_controller_update(*memory, asked, count, ctypes.byref(settings), out, count, ctypes.byref(flags),
                                                           ctypes.byref(place))
            if record.call(code, out, flags, place, *(one.now.motion for one in places)) == 0 and head.mode != online._STOPPING:
                for one, answer in zip(now, out):
                    one.current = answer.state
        loops += record.codes[first:]
    return *record.done(), not any(plans), not any(loops)


# The kinds of inputs: next to 7000 s, and those of which none is refused.
LATE, FREE = ("late", "late group", "late alone"), ("line alone", "whole cycles")
UNREAD = (*LATE, *FREE, "one", "several")


def unread_inputs(rng):
    """(kind, C input or joints) with a number that is not read."""
    joint = motion.Joint
    # From speed 0 without a jerk limit to a target in motion, next to 7000 s: raised limits would save the refused ones.
    late = [joint((0.0, 0.0, 0.0), (math.nextafter(6999.5, side), 1.0, 0.0), 1.0, 1.0) for side in (0.0, 7000.0)]
    late += [joint((0.0, 0.0, 0.0), (0.0, math.nextafter(7.0, side), 0.0), 1.0, 1e-3, control="velocity") for side in (0.0, 8.0)]
    sided = joint((0.0, 0.0, 0.0), (1.0, 0.75, 0.0), 1.0, 1.0, 20.0, control="velocity", v_min=-0.5, a_min=-0.25)
    for one in late:
        yield "late", motion._request(one.current, one.target, one.v_max, one.a_max, one.j_max, one.control)
        for other in late:
            yield "late group", motion._requests([one, other])
        yield "late group", motion._requests([one, joint((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 1.0, 1.0, 10.0)])
        yield "late alone", motion._requests([one._replace(mode="independent"), joint((0.5, 0.25, 0.125), mode="off")])
    # A hair more than 2 s, so a whole number of cycles only under raised limits.
    hair = joint((0.0, 0.0, 0.0), (math.nextafter(1.5, 2.0), 1.0, 0.0), 1.0, 1.0)
    yield "whole cycles", motion._request(hair.current, hair.target, hair.v_max, hair.a_max, hair.j_max, hair.control)
    yield "whole cycles", motion._requests([hair])
    yield "whole cycles", motion._requests([hair, joint((0.0, 0.0, 0.0), (0.5, 0.0, 0.0), 1.0, 1.0, 10.0)])
    yield "line alone", motion._requests([hair._replace(mode="line")])
    yield "line alone", motion._requests([hair._replace(mode="line"), joint((0.0, 0.0, 0.0), (0.5, 0.0, 0.0), 1.0, 1.0, 10.0)])
    cases = [c for _, _, c in check_library.cases()] + [c for c, _ in check_library.refusals()]
    cases += [dict(current=(0.0, 0.0, 0.0), target=(1.0, 0.75, 0.0), v_max=1.0, a_max=1.0, j_max=j, control=control, v_min=-0.5, a_min=-0.25)
              for control, j in (("velocity", 20.0), ("velocity", math.inf), ("position", math.inf))]
    for v, a, control in itertools.product((math.inf, 0.0, 1.0), (math.inf, 0.0, 1.0), ("position", "velocity")):
        for v0, vf in ((0.0, 0.0), (0.0, 0.5), (0.5, 0.0), (0.5, 0.5), (1.5, 0.5)):
            cases.append(dict(current=(0.0, v0, 0.0), target=(1.0, vf, 0.0), v_max=v, a_max=a, j_max=math.inf, control=control))
    found = {}
    for c in cases:
        try:
            made = request(c)
        except motion.Error:
            continue
        kind = (made.control, made.limits.j_max == math.inf, made.limits.a_max in (0.0, math.inf))
        found[kind] = found.get(kind, 0) + 1
        if not_read(made) and found[kind] <= 40:
            yield "one", made
    for joints in itertools.chain(check_joint_modes.FIXED, check_joint_modes.calls(rng, 400), [[sided, late[0]], [sided, sided]]):
        try:
            made = motion._requests(joints)
        except motion.Error:
            continue
        if any(map(not_read, made)):
            yield "several", made


def answers(library):
    """What `unread` asks: the answers of this library for one joint or for several."""
    return lambda made, rng: (several_answers if isinstance(made, ctypes.Array) else one_answer)(library, made, rng)


def unread(answer, inputs, times=6):
    """(failures, counts): the answers with other bits in what is not read. By kind of input the counts are those with a plan, those whose
    loops succeeded in every call, and all."""
    rng, failures, counts = random.Random(199), [], {kind: (0, 0, 0) for kind in UNREAD}
    for kind, made in inputs:
        plain = answer(made, None)
        counts[kind] = tuple(map(sum, zip(counts[kind], (plain[2], plain[3], 1))))
        if any(answer(made, rng) != plain for _ in range(times)):
            failures.append(f"{kind}: other bits in what is not read change the answer: {bytes(made).hex()}")
    for kind, (planned, looped, total) in counts.items():
        if not planned or not looped:
            failures.append(f"of the {total} inputs '{kind}' {planned} have a plan and {looped} a loop that succeeds")
        elif kind not in FREE and planned == total:
            failures.append(f"no input '{kind}' is refused")
    return failures, counts


def answered(first):
    """By kind of job (the first word of its name): in how many did every call succeed, and how many there are."""
    counts = {}
    for name, (_, codes) in first.items():
        kind = name.split()[0]
        ok, total = counts.get(kind, (0, 0))
        counts[kind] = (ok + all(code == 0 for code in codes), total + 1)
    return counts


def one_sided(counts):
    """A kind of job in which no job had every call succeed, or none had a refusal where refusals are its point."""
    failures = []
    for kind in ("plan", "open", "small", "axes", "joints", "loop", "controller", "stop", "halt", "sided", "group"):
        if counts.get(kind, (0, 0))[0] == 0:
            failures.append(f"in no job of the kind '{kind}' did every call succeed")
    for kind in ("refusal", "words", "open", "axes", "joints"):
        ok, total = counts.get(kind, (0, 0))
        if ok == total:
            failures.append(f"no job of the kind '{kind}' was refused")
    return failures


def main():
    started = time.perf_counter()
    library = motion._load()
    todo = jobs(library)
    failures, overlaps, first = repeat(todo)
    counts = answered(first)
    failures += one_sided(counts)
    changed, tried = unread(answers(library), unread_inputs(random.Random(198)))
    failures += changed
    for failure in failures[:25]:
        print("FAIL", failure)
    kinds = ", ".join(f"{kind} {ok}/{total}" for kind, (ok, total) in sorted(counts.items()))
    calls = sum(len(codes) for _, codes in first.values())
    print(f"{len(todo)} jobs of {calls} calls (every call succeeded/all: {kinds}), each once alone and {ROUNDS} "
          f"times on each of {THREADS} threads; {overlaps} jobs began while another was under way; "
          f"{time.perf_counter() - started:.1f} s")
    print(f"other bits in what is not read (planned/looped/all: {', '.join(f'{kind} {"/".join(map(str, n))}' for kind, n in tried.items())})")
    print(f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
