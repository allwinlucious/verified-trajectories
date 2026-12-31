//! Changed floating-point settings through a Rust declaration of the C interface: the number that include/motion.h gives them, and a
//! motion that is left as it was. examples/library/run.sh builds and runs it; tests/interfaces/float_settings.c has every function and setting.
use std::arch::asm;

const MOTION_OK: u32 = 0;
const MOTION_FLOAT_SETTINGS: u32 = 9;
const DEFAULT: u32 = 0x1f80;

#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq, Debug)]
struct State { p: f64, v: f64, a: f64 }
#[repr(C)]
struct Limits { v_max: f64, a_max: f64, j_max: f64, v_min: f64, a_min: f64 }
#[repr(C)]
struct Input { control: u32, current: State, target: State, limits: Limits, tolerance: f64 }
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq, Debug)]
struct Trajectory { row: u32, flip: u32, words: [u64; 13], lead: u32, down: u32, way: [u64; 6] }

#[link(name = "motion")]
extern "C" {
    fn motion_plan(input: *const Input, out: *mut Trajectory) -> u32;
}

/// The control word MXCSR of this thread. Rust itself assumes the default one, so nothing but the call is made under another.
fn plan_under(word: u32, input: &Input, out: &mut Trajectory) -> u32 {
    unsafe {
        asm!("ldmxcsr [{}]", in(reg) &word);
        let code = motion_plan(input, out);
        asm!("ldmxcsr [{}]", in(reg) &DEFAULT);
        code
    }
}

fn main() {
    let input = Input {
        control: 0,
        current: State::default(),
        target: State { p: 1.0, ..State::default() },
        limits: Limits { v_max: 1.0, a_max: 4.0, j_max: 30.0, v_min: 0.0, a_min: 0.0 },
        tolerance: 0.0,
    };
    let mut first = Trajectory::default();
    assert_eq!(plan_under(DEFAULT, &input, &mut first), MOTION_OK);
    let settings = [0x2000, 0x4000, 0x6000, 0x8000, 0x0040, 0x8040]; // down, up, toward zero, flush-to-zero, denormals-are-zero, both
    for changed in settings {
        let mut out = Trajectory { row: 77, ..Trajectory::default() };
        let before = out;
        assert_eq!(plan_under(DEFAULT | changed, &input, &mut out), MOTION_FLOAT_SETTINGS, "{changed:#x}");
        assert_eq!(out, before);
        assert_eq!(plan_under(DEFAULT, &input, &mut out), MOTION_OK);
        assert_eq!(out, first);
    }
    println!("Rust: refused under {} changed settings", settings.len());
}
