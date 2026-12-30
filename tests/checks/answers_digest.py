"""Every byte that the C library writes on fixed inputs, as one digest per job: to compare two builds of it.

    MOTION_LIBRARY=build/libmotion.so docker compose run --rm rattle python3 tests/checks/answers_digest.py write > build/answers.txt
    docker compose run --rm py python tests/checks/answers_digest.py compare build/answers-before.txt build/answers.txt

The jobs are those of tests/checks/check_repeat.py (every public C function, answered and refused, small moves under
limits near 1e9, arbitrary bits), and three denser kinds:

- for every case of tests/checks/check_library.py: the plan, its duration, 97 samples and the jerk at the same times,
  from the start to past the end, and a run of the controller across the whole motion and past its end, with a protective stop in the middle
  for every fourth case;
- trajectories of arbitrary finite words that `plan` never made, sampled and timed, with their jerk: on these
  the enclosures often cannot tell and the exact numbers decide;
- controllers whose memory holds such a trajectory, at cycle counts up to 2^53, updated five times;
- groups of joints that arrive together (those of tests/checks/check_joint_modes.py), each motion sampled from its start to
  past its end, followed by the loop for several joints with a stop, and shared motions of arbitrary finite words.

A line is the name of a job, the number of its calls that returned 0, the number of its calls, and the SHA-256 of
every result code and every byte that the library wrote or was to leave alone. `compare` fails on a file without
jobs, on a job that is in one file only or twice in a file, and on any line that differs. A job `moves ...` of a library
without motion_moves_sample has the digest `missing`: `compare` counts those that only the first library misses, and fails on the others.
"""
import ctypes
import hashlib
import math
import random
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_cycle_cost  # noqa: E402
import check_joint_modes  # noqa: E402
import check_library  # noqa: E402  (it adds python/ to the path)
import check_repeat  # noqa: E402
import motion  # noqa: E402
from check_repeat import Record, request, room  # noqa: E402
from motion import controller as online  # noqa: E402

SAMPLES = 97
CYCLES = 160  # of the controller within a motion; half as many again after its end
FORGED = 600
GROUPS = 200
SHARED = 1500
STOPPING = 2  # _Head.mode during a protective stop: `update` then follows whatever its input


def dense_job(library, c, stops):
    def run():
        record = Record()
        raw = room(motion._Trajectory)
        if record.call(library.motion_plan(ctypes.byref(request(c)), ctypes.byref(raw)), raw) != 0:
            return record.done()
        seconds = room(ctypes.c_double)
        if record.call(library.motion_duration(ctypes.byref(raw), ctypes.byref(seconds)), seconds) != 0:
            return record.done()
        for i in range(SAMPLES):
            state = room(motion._State)
            t = seconds.value * i / (SAMPLES - 9)  # the last eight are after the end
            record.call(library.motion_sample(ctypes.byref(raw), t, ctypes.byref(state)), state)
            jerk = room(ctypes.c_double)
            record.call(library.motion_jerk(ctypes.byref(raw), t, ctypes.byref(jerk)), jerk)
        cycle = min(1e3, max(1e-6, seconds.value / CYCLES))
        memory = room(online._Controller)
        record.call(library.motion_controller_init_0_2(ctypes.byref(memory), cycle), memory)
        state = c["current"]
        for k in range(CYCLES + CYCLES // 2):
            if stops and k == CYCLES // 2:
                limits = motion._Limits(c["v_max"], c["a_max"], c["j_max"])
                record.call(library.motion_controller_stop(ctypes.byref(memory), ctypes.byref(limits)), memory)
            out = room(online._Output)
            result = record.call(library.motion_controller_update(
                ctypes.byref(memory), ctypes.byref(request(dict(c, current=state))), ctypes.byref(out)), out, memory)
            if result == 0:
                state = (out.state.p, out.state.v, out.state.a)
        return record.done()
    return run


def finite(rng):
    """A finite binary64 number of any size, as a word: mostly ordinary, some tiny, huge, zero or subnormal."""
    kind = rng.randrange(10)
    if kind == 0:
        return 0
    if kind == 1:
        return rng.getrandbits(52) | (rng.getrandbits(1) << 63)  # subnormal
    exponent = rng.randrange(1, 2047) if kind == 2 else 1023 + rng.randrange(-40, 41)
    return (rng.getrandbits(1) << 63) | (exponent << 52) | rng.getrandbits(52)


def forged_words(rng):
    """(row, flip, thirteen words, a time, a count of cycles, a cycle time) that `plan` need not have made."""
    words = [finite(rng) for _ in range(13)]
    words[6] &= ~(1 << 63)  # the jerk: positive, except where it is zero
    time = struct.unpack("<d", struct.pack("<Q", finite(rng) & ~(1 << 63)))[0]
    count = rng.choice((0, 1, 2, rng.randrange(1000), rng.randrange(2 ** 53 - 8)))
    cycle = math.exp(rng.uniform(math.log(1e-6), math.log(1e3)))
    return rng.randrange(7), rng.randrange(2), words, time, count, cycle


def forged_job(library, row, flip, words, time, count, cycle):
    def run():
        record = Record()
        forged = motion._Trajectory(row, flip, (ctypes.c_uint64 * 13)(*words))
        state, seconds = room(motion._State), room(ctypes.c_double)
        record.call(library.motion_sample(ctypes.byref(forged), time, ctypes.byref(state)), state)
        record.call(library.motion_sample(ctypes.byref(forged), 0.0, ctypes.byref(state)), state)
        record.call(library.motion_duration(ctypes.byref(forged), ctypes.byref(seconds)), seconds)
        jerk = room(ctypes.c_double)
        record.call(library.motion_jerk(ctypes.byref(forged), time, ctypes.byref(jerk)), jerk)
        record.call(library.motion_jerk(ctypes.byref(forged), 0.0, ctypes.byref(jerk)), jerk)
        zero = motion._State(0.0, 0.0, 0.0)
        own = motion._Move(0, 0, (ctypes.c_uint64 * 41)(row | flip << 32, *words))
        joint = motion._Joint(current=zero, target=zero, limits=motion._Limits(1.0, 1.0, 1.0))
        memory = online._Controller(online._Head(cycle=cycle, mode=STOPPING, size=1),
                                    (online._Place * 1)(online._Place(now=online._Held(joint=joint, motion=own, count=count))))
        for _ in range(5):
            out = room(online._Output)
            record.call(library.motion_controller_update(
                ctypes.byref(memory), ctypes.byref(request(dict(current=(0.0, 0.0, 0.0), target=(0.0, 0.0, 0.0),
                                                                 v_max=1.0, a_max=1.0, j_max=1.0))),
                ctypes.byref(out)), out, memory)
        return record.done()
    return run


def group_job(library, joints):
    def run():
        record = Record()
        count, request = len(joints), motion._requests(joints)
        raw, cycles, place = room(motion._Move * count), room(ctypes.c_uint64), room(ctypes.c_uint32)
        if record.call(library.motion_plan_joints(request, count, None, raw, count, ctypes.byref(cycles), ctypes.byref(place)),
                       raw, cycles, place) != 0:
            return record.done()
        for move in raw[:7]:
            seconds = room(ctypes.c_double)
            record.call(library.motion_move_duration(ctypes.byref(move), ctypes.byref(seconds)), seconds)
            for i in range(49):
                state = room(motion._State)
                t = seconds.value * i / 40  # the last eight are after the end
                record.call(library.motion_move_sample(ctypes.byref(move), t, ctypes.byref(state)), state)
        return record.done()
    return run


def shared_job(library, line):
    """A shared motion of arbitrary words, as tests/checks/check_cycle_cost.py writes one."""
    def run():
        record = Record()
        kind, down, *words = (int(field) for field in line.split())
        cycle = struct.unpack("<d", struct.pack("<Q", words[27]))[0]
        move = motion._Move(1, 0, (ctypes.c_uint64 * 41)(*[0] * 14, kind | down << 32, *words[:26]))
        for t in (words[26] * cycle, 0.0, 1e-3):
            state = room(motion._State)
            record.call(library.motion_move_sample(ctypes.byref(move), t, ctypes.byref(state)), state)
        return record.done()
    return run


def jobs(library):
    out = list(check_repeat.jobs(library))
    for i, (name, _, c) in enumerate(check_library.cases()):
        out.append((f"dense {name}", dense_job(library, c, i % 4 == 0)))
    rng = random.Random(20261225)
    for i in range(FORGED):
        out.append((f"forged {i}", forged_job(library, *forged_words(rng))))
    for i, joints in enumerate(check_joint_modes.calls(rng, GROUPS)):
        out.append((f"group {i}", group_job(library, joints)))
        if i % 4 == 0 and not isinstance(check_joint_modes.expected(joints), set):
            out.append((f"group loop {i}", check_repeat.joint_loop_job(library, joints, 2.0 ** -7, (0.25, 0.1, 0.0))))
    for i in range(SHARED):
        out.append((f"shared {i}", shared_job(library, check_cycle_cost.share(rng, i))))
    return out


MISSING = "missing"


def write(library, out=sys.stdout):
    names = set()
    for name, job in jobs(library):
        if name in names:
            raise SystemExit(f"two jobs are named {name!r}")
        names.add(name)
        answers = job()
        if answers is None:
            out.write(f"{name}\t0\t0\t{MISSING}\n")
            continue
        data, codes = answers
        digest = hashlib.sha256(data).hexdigest()
        out.write(f"{name}\t{sum(code == 0 for code in codes)}\t{len(codes)}\t{digest}\n")
    return 0


def read(path):
    """({name: the rest of its line}, failures) of a file that `write` made."""
    rows, failures = {}, []
    for number, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        fields = line.split("\t")
        if len(fields) != 4 or len(fields[3]) != 64 and not (fields[0].startswith("moves ") and fields[1:] == ["0", "0", MISSING]):
            failures.append(f"{path}:{number}: not a line of this tool")
            continue
        if fields[0] in rows:
            failures.append(f"{path}: the job {fields[0]!r} is there twice")
        rows[fields[0]] = tuple(fields[1:])
    if not rows:
        failures.append(f"{path}: no job")
    return rows, failures


def compare(before_path, after_path):
    """The failures of two files, and a line that says what was compared."""
    before, failures = read(before_path)
    after, more = read(after_path)
    failures += more
    new = [name for name in before if before[name][2] == MISSING and after.get(name, before[name])[2] != MISSING]
    failures += [f"{name}: its function is missing in {after_path}" for name in after if after[name][2] == MISSING]
    for name in before:
        if name not in after:
            failures.append(f"{name}: only in {before_path}")
        elif before[name] != after[name] and name not in new:
            failures.append(f"{name}: differs ({' '.join(before[name])} against {' '.join(after[name])})")
    failures += [f"{name}: only in {after_path}" for name in after if name not in before]
    calls = sum(int(row[1]) for row in after.values())
    answered = sum(int(row[0]) for row in after.values())
    summary = f"{len(after)} jobs of {calls} calls, {answered} of them answered with 0"
    return failures, summary + (f"; {len(new)} jobs not compared, as the first library has no such function" if new else "")


def main(argv):
    if len(argv) == 2 and argv[1] == "write":
        return write(motion._load())
    if len(argv) == 4 and argv[1] == "compare":
        failures, summary = compare(argv[2], argv[3])
        for failure in failures[:40]:
            print("FAIL", failure)
        print(summary)
        print(f"{len(failures)} failures")
        return 1 if failures else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
