//! The fastest 1 m move from rest to rest, sampled at 0.5 s, through include/motion.h.
#[repr(C)] struct State { p: f64, v: f64, a: f64 }
#[repr(C)] struct Limits { v_max: f64, a_max: f64, j_max: f64, v_min: f64, a_min: f64 }
#[repr(C)] struct Input { control: u32, current: State, target: State, limits: Limits, tolerance: f64 }
#[repr(C)] struct Trajectory { row: u32, flip: u32, words: [u64; 13], lead: u32, down: u32, way: [u64; 6] }

#[link(name = "motion")]
extern "C" {
    fn motion_plan(input: *const Input, out: *mut Trajectory) -> u32;
    fn motion_duration(trajectory: *const Trajectory, seconds: *mut f64) -> u32;
    fn motion_sample(trajectory: *const Trajectory, t: f64, out: *mut State) -> u32;
}

fn main() {
    let rest = |p| State { p, v: 0.0, a: 0.0 };
    let limits = Limits { v_max: 1.0, a_max: 3.0, j_max: 20.0, v_min: 0.0, a_min: 0.0 };
    let input = Input { control: 0, current: rest(0.0), target: rest(1.0), limits, tolerance: 0.0 }; // 0: position
    let mut trajectory = Trajectory { row: 0, flip: 0, words: [0; 13], lead: 0, down: 0, way: [0; 6] };
    let (mut duration, mut state) = (0.0, rest(0.0));
    // SAFETY: each pointer is to a whole value of the type that the header declares.
    unsafe {
        assert_eq!(motion_plan(&input, &mut trajectory), 0);
        assert_eq!(motion_duration(&trajectory, &mut duration), 0);
        assert_eq!(motion_sample(&trajectory, 0.5, &mut state), 0);
    }
    println!("{duration:?} {:?} {:?} {:?}", state.p, state.v, state.a);
}
