/* Every function of the C interface under changed floating-point settings (spec/motion.md, chapter 2): each other rounding mode,
 * flush-to-zero, denormals-are-zero, and all of them together. A call has to return MOTION_FLOAT_SETTINGS, leave every byte of the
 * caller's memory and the control word MXCSR as they were, and answer again, with the same bytes, once the settings are restored.
 * Rattle's logic knows only the default settings, so no proof can say this.
 * examples/library/run.sh builds and runs it, and builds it once more with -ffast-math and FAST_MATH, where the program starts with
 * wrong settings. tests/unit/test_library_interface.py checks that TESTS names every function of the headers. */
#include <pthread.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <xmmintrin.h>

#include "motion.h"
#include "motion_controller.h"
#include "motion_joints_controller.h"
#include "motion_queries.h"

#define FLAGS 0x3fu /* which exceptions were seen: every operation may set them */
#define DAZ 0x40u
#define FTZ 0x8000u
#define DEFAULT 0x1f80u /* round to nearest, subnormals kept, every exception masked */

/* What the calls read, and what they write. */
static motion_input input;
static motion_axis axes[3];
static motion_joint joints[3];
static const motion_joints_settings settings = {0, 0};
static motion_limits limits = {1, 4, 30, 0, 0};
static motion_timing timing = {2, 1};
static motion_limits joints_limits[3];
static motion_trajectory trajectory;
static motion_move moves[3];

static struct {
    motion_trajectory trajectory;
    motion_trajectory trajectories[3];
    motion_move moves[3];
    uint64_t cycles;
    motion_held held;
    motion_controller controller;
    motion_joints_head head;
    motion_joint_place places[3];
    motion_output output;
    motion_output joints_output[3];
    motion_joints_flags flags;
    motion_state state;
    motion_state states[3];
    motion_reason reason;
    double times[3];
    motion_range range;
    motion_instant instant;
    motion_span span;
    motion_phase_list phases;
    double seconds;
} m, start, answer;
static uint32_t joint;

/* The name, the call, and the same call with null pointers. */
#define TESTS(T) \
    T(motion_plan, (&input, &m.trajectory), (NULL, NULL)) \
    T(motion_replan, (&m.held, 0, 0.001, &input), (NULL, 0, 0.001, NULL)) \
    T(motion_sample, (&trajectory, 0.3, &m.state), (NULL, 0.3, NULL)) \
    T(motion_duration, (&trajectory, &m.seconds), (NULL, NULL)) \
    T(motion_recovery, (&trajectory, &m.seconds), (NULL, NULL)) \
    T(motion_jerk, (&trajectory, 0.3, &m.seconds), (NULL, 0.3, NULL)) \
    T(motion_check, (&input, &m.reason), (NULL, NULL)) \
    T(motion_plan_axes, (axes, 3, 0, m.trajectories, 3), (NULL, 0, 0, NULL, 0)) \
    T(motion_check_axes, (axes, 3, 0, &m.reason), (NULL, 0, 0, NULL)) \
    T(motion_shortest_times, (axes, 3, m.times, 3), (NULL, 0, NULL, 0)) \
    T(motion_plan_joints, (joints, 3, &settings, m.moves, 3, &m.cycles, &joint), (NULL, 0, NULL, NULL, 0, NULL, NULL)) \
    T(motion_move_sample, (&moves[0], 0.3, &m.state), (NULL, 0.3, NULL)) \
    T(motion_moves_sample, (moves, 3, 0.3, m.states, 3), (NULL, 0, 0.3, NULL, 0)) \
    T(motion_move_duration, (&moves[0], &m.seconds), (NULL, NULL)) \
    T(motion_move_recovery, (&moves[0], &m.seconds), (NULL, NULL)) \
    T(motion_move_jerk, (&moves[0], 0.3, &m.seconds), (NULL, 0.3, NULL)) \
    T(motion_moves_duration, (moves, 3, &m.span), (NULL, 0, NULL)) \
    T(motion_extrema, (&trajectory, &m.range), (NULL, NULL)) \
    T(motion_first_time_at, (&trajectory, 0.5, 0, &m.instant), (NULL, 0.5, 0, NULL)) \
    T(motion_first_time_at_speed, (&trajectory, 0.5, 0, &m.instant), (NULL, 0.5, 0, NULL)) \
    T(motion_phases, (&trajectory, &m.phases), (NULL, NULL)) \
    T(motion_move_extrema, (&moves[0], &m.range), (NULL, NULL)) \
    T(motion_move_first_time_at, (&moves[0], 0.1, 0, &m.instant), (NULL, 0.1, 0, NULL)) \
    T(motion_move_first_time_at_speed, (&moves[0], 0.1, 0, &m.instant), (NULL, 0.1, 0, NULL)) \
    T(motion_move_phases, (&moves[0], &m.phases), (NULL, NULL)) \
    T(motion_controller_init, (&m.controller, 0.002), (NULL, 0.002)) \
    T(motion_controller_update, (&m.controller, &input, &m.output), (NULL, NULL, NULL)) \
    T(motion_controller_update_timed, (&m.controller, &input, &timing, &m.output), (NULL, NULL, NULL, NULL)) \
    T(motion_controller_set_cycle, (&m.controller, 0.002), (NULL, 0.002)) \
    T(motion_controller_stop, (&m.controller, &limits), (NULL, NULL)) \
    T(motion_controller_release, (&m.controller), (NULL)) \
    T(motion_stop, (&input.current, &limits, &m.trajectory), (NULL, NULL, NULL)) \
    T(motion_joints_controller_init, (&m.head, m.places, 3, 0.002), (NULL, NULL, 0, 0.002)) \
    T(motion_joints_controller_update, (&m.head, m.places, 3, joints, 3, &settings, m.joints_output, 3, &m.flags, &joint), \
      (NULL, NULL, 0, NULL, 0, NULL, NULL, 0, NULL, NULL)) \
    T(motion_joints_controller_set_cycle, (&m.head, m.places, 3, 0.002), (NULL, NULL, 0, 0.002)) \
    T(motion_joints_controller_stop, (&m.head, m.places, 3, joints_limits, 3, &joint), (NULL, NULL, 0, NULL, 0, NULL)) \
    T(motion_joints_controller_release, (&m.head), (NULL))

#define DEFINE(name, given, nulls) \
    static uint32_t call_##name(void) { return name given; } \
    static uint32_t null_##name(void) { return name nulls; }
TESTS(DEFINE)
#define ROW(name, given, nulls) {#name, call_##name, null_##name},
static const struct {
    const char *name;
    uint32_t (*call)(void), (*null)(void);
} tests[] = {TESTS(ROW)};
enum { COUNT = sizeof tests / sizeof tests[0] };

static int failures;
#define CHECK(claim, what) \
    do { \
        if (!(claim)) { \
            fprintf(stderr, "line %d: %s: %s\n", __LINE__, what, #claim); \
            failures++; \
        } \
    } while (0)

/* The return code of a call made under the control word `word`, which it has to leave as it is. */
static uint32_t under(unsigned word, uint32_t (*call)(void), const char *name) {
    unsigned before = _mm_getcsr(), after;
    uint32_t code;
    _mm_setcsr(word);
    code = call();
    after = _mm_getcsr();
    _mm_setcsr(before);
    CHECK((after & ~FLAGS) == (word & ~FLAGS), name);
    return code;
}

/* A thread has settings of its own: those of the thread that started it, until it changes them. */
static void *other_thread(void *code) {
    _mm_setcsr(DEFAULT | FTZ);
    *(uint32_t *)code = call_motion_plan();
    return NULL;
}

static void prepare(void) {
    uint32_t i;
    input.control = MOTION_POSITION;
    input.target.p = 1;
    input.limits = limits;
    for (i = 0; i < 3; i++) {
        axes[i].target = joints[i].target.p = 0.2 * (i + 1);
        axes[i].limits = joints[i].limits = joints_limits[i] = limits;
    }
}

int main(void) {
    unsigned rounding, flush;
    int i, settings = 0;
    uint32_t code = 0;
    pthread_t thread;

    prepare();
#ifdef FAST_MATH /* gcc -ffast-math: the program starts with wrong settings, without a line that sets them */
    CHECK((_mm_getcsr() & (FTZ | DAZ)) == (FTZ | DAZ), "-ffast-math sets no flags here, so nothing is tested");
    for (i = 0; i < COUNT; i++) CHECK(tests[i].call() == MOTION_FLOAT_SETTINGS, tests[i].name);
    _mm_setcsr(DEFAULT);
    CHECK(call_motion_plan() == MOTION_OK, "restored");
    printf("built with -ffast-math: %d functions refuse\n", (int)COUNT);
    return failures != 0;
#endif

    CHECK((_mm_getcsr() & ~FLAGS) == DEFAULT, "the program starts with the default settings");
    memset(&m, 0x5a, sizeof m);
    memset(&m.held, 0, sizeof m.held);
    CHECK(motion_plan(&input, &trajectory) == MOTION_OK && motion_plan_joints(joints, 3, NULL, moves, 3, NULL, NULL) == MOTION_OK, "plans");
    CHECK(motion_controller_init(&m.controller, 0.001) == MOTION_OK && call_motion_controller_update() == MOTION_OK, "one joint");
    CHECK(motion_joints_controller_init(&m.head, m.places, 3, 0.001) == MOTION_OK && call_motion_joints_controller_update() == MOTION_OK, "three joints");
    memset(&m.output, 0x5a, sizeof m.output);
    memset(m.joints_output, 0x5a, sizeof m.joints_output);
    memset(&m.flags, 0x5a, sizeof m.flags);
    memcpy(&start, &m, sizeof m);

    for (i = 0; i < COUNT; i++) {
        const char *name = tests[i].name;
        memcpy(&m, &start, sizeof m);
        /* A release writes only during a stop. The rows after it do not read that controller. */
        if (strcmp(name, "motion_controller_release") == 0) CHECK(call_motion_controller_stop() == MOTION_OK, name);
        if (strcmp(name, "motion_joints_controller_release") == 0) CHECK(call_motion_joints_controller_stop() == MOTION_OK, name);
        memcpy(&start, &m, sizeof m);
        CHECK(under(DEFAULT, tests[i].call, name) == MOTION_OK, name);
        memcpy(&answer, &m, sizeof m);
        /* Otherwise "nothing is written" would say nothing. */
        CHECK(memcmp(&answer, &start, sizeof m) != 0, name);
        CHECK(under(DEFAULT, tests[i].null, name) == MOTION_INVALID_INPUT, name);

        for (rounding = 0; rounding < 4; rounding++) {
            for (flush = 0; flush < 4; flush++) {
                const unsigned word = DEFAULT | rounding << 13 | (flush & 1 ? FTZ : 0) | (flush & 2 ? DAZ : 0);
                const int names_joint = strstr(name, "plan_joints") || strstr(name, "joints_controller_update") || strstr(name, "joints_controller_stop");
                if (word == DEFAULT) continue;
                settings++;
                memcpy(&m, &start, sizeof m);
                joint = 7;
                CHECK(under(word, tests[i].call, name) == MOTION_FLOAT_SETTINGS, name);
                CHECK(memcmp(&m, &start, sizeof m) == 0, name);
                CHECK(joint == (names_joint ? MOTION_NO_JOINT : 7), name);
                CHECK(under(word, tests[i].null, name) == MOTION_FLOAT_SETTINGS, name);
                /* The settings are restored: the same answer. */
                CHECK(under(DEFAULT, tests[i].call, name) == MOTION_OK && memcmp(&m, &answer, sizeof m) == 0, name);
            }
        }
        /* The sticky flags are no settings. */
        memcpy(&m, &start, sizeof m);
        CHECK(under(DEFAULT | FLAGS, tests[i].call, name) == MOTION_OK, name);
    }

    CHECK(pthread_create(&thread, NULL, other_thread, &code) == 0 && pthread_join(thread, NULL) == 0, "a thread");
    CHECK(code == MOTION_FLOAT_SETTINGS && call_motion_plan() == MOTION_OK, "a thread with settings of its own");

    printf("%d functions, each refused under %d changed settings\n", (int)COUNT, settings / (int)COUNT);
    return failures != 0;
}
