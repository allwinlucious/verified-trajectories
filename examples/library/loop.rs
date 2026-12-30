//! A 1 kHz control loop, through include/motion_controller.h: move 1 m, and brake to rest from the
//! 500th cycle on.
#[repr(C)] #[derive(Clone, Copy, Default)] struct State { p: f64, v: f64, a: f64 }
#[repr(C)] #[derive(Clone, Copy, Default)] struct Limits { v_max: f64, a_max: f64, j_max: f64, v_min: f64, a_min: f64 }
#[repr(C)] struct Input { control: u32, current: State, target: State, limits: Limits }
#[repr(C)] struct Move { shared: u32, spare: u32, words: [u64; 41], lead: u32, down: u32, way: [u64; 6] }
impl Default for Move { fn default() -> Self { Move { shared: 0, spare: 0, words: [0; 41], lead: 0, down: 0, way: [0; 6] } } }
#[repr(C)] #[derive(Default)] struct Output { state: State, time: f64, finished: u32, new_calculation: u32, jerk: f64 }
#[repr(C)] #[derive(Default)] struct Joint { mode: u32, control: u32, current: State, target: State, limits: Limits }
#[repr(C)] #[derive(Default)] struct JointHeld { joint: Joint, motion: Move, count: u64, passed_low: u64, passed_high: u64 }
#[repr(C)] #[derive(Default)] struct JointsHead { cycle: f64, mode: u64, size: u64, least: f64, whole: u64 }
#[repr(C)] #[derive(Default)] struct JointPlace { now: JointHeld, next: JointHeld, answer: Output }
#[repr(C)] #[derive(Default)] struct Controller { head: JointsHead, place: [JointPlace; 1] }

#[link(name = "motion")]
extern "C" {
    #[link_name = "motion_controller_init_0_2"] // the name in the library changes with the struct
    fn motion_controller_init(controller: *mut Controller, cycle: f64) -> u32;
    fn motion_controller_update(controller: *mut Controller, input: *const Input, out: *mut Output) -> u32;
    fn motion_controller_stop(controller: *mut Controller, limits: *const Limits) -> u32;
}

fn main() {
    let rest = |p| State { p, v: 0.0, a: 0.0 };
    let limits = Limits { v_max: 1.0, a_max: 4.0, j_max: 30.0, v_min: 0.0, a_min: 0.0 };
    let mut input = Input { control: 0, current: rest(0.0), target: rest(1.0), limits }; // 0: position
    let stop = Limits { v_max: 1.0, a_max: 8.0, j_max: 100.0, v_min: 0.0, a_min: 0.0 };
    let (mut controller, mut output) = (Controller::default(), Output::default());
    let mut cycles = 0;
    // SAFETY: each pointer is to a whole value of the type that the header declares.
    unsafe {
        assert_eq!(motion_controller_init(&mut controller, 0.001), 0);
        while output.finished == 0 {
            if cycles == 500 {
                assert_eq!(motion_controller_stop(&mut controller, &stop), 0);
            }
            assert_eq!(motion_controller_update(&mut controller, &input, &mut output), 0);
            input.current = output.state; // here a robot would be sent this state
            cycles += 1;
        }
    }
    println!("{cycles} {:?} {:?} {:?}", output.state.p, output.state.v, output.state.a);
}
