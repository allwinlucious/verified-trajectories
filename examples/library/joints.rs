//! A 1 kHz control loop for three joints, through include/motion_joints_controller.h. The first two arrive together; the
//! third follows a target that moves in every cycle, which does not keep them from arriving. From the 1500th cycle on all of them
//! brake to rest.
#[repr(C)] #[derive(Clone, Copy, Default)] struct State { p: f64, v: f64, a: f64 }
#[repr(C)] #[derive(Clone, Copy, Default)] struct Limits { v_max: f64, a_max: f64, j_max: f64 }
#[repr(C)] #[derive(Clone, Copy, Default)]
struct Joint { mode: u32, control: u32, current: State, target: State, limits: Limits }
#[repr(C)] #[derive(Default)] struct Joints { count: u32, spare: u32, min_duration: f64, cycle: f64, joints: [Joint; 32] }
#[repr(C)] #[derive(Clone, Copy)] struct Move { shared: u32, spare: u32, words: [u64; 41], lead: u32, down: u32, way: [u64; 6] }
impl Default for Move { fn default() -> Self { Move { shared: 0, spare: 0, words: [0; 41], lead: 0, down: 0, way: [0; 6] } } }
#[repr(C)] #[derive(Clone, Copy, Default)] struct JointHeld { joint: Joint, motion: Move, count: u64, passed_low: u64, passed_high: u64 }
#[repr(C)] #[derive(Default)] struct JointsController { cycle: f64, mode: u64, size: u64, least: f64, whole: u64, held: [JointHeld; 32] }
#[repr(C)] #[derive(Clone, Copy, Default)] struct Output { state: State, time: f64, finished: u32, new_calculation: u32, jerk: f64 }
#[repr(C)] #[derive(Default)] struct JointsOutput { joints: [Output; 32], finished: u32, new_calculation: u32 }
#[repr(C)] #[derive(Default)] struct JointsLimits { count: u32, limits: [Limits; 32] }

#[link(name = "motion")]
extern "C" {
    fn motion_joints_controller_init(controller: *mut JointsController, cycle: f64) -> u32;
    fn motion_joints_controller_update(
        controller: *mut JointsController, input: *const Joints, out: *mut JointsOutput, joint: *mut u32,
    ) -> u32;
    fn motion_joints_controller_stop(controller: *mut JointsController, limits: *const JointsLimits, joint: *mut u32) -> u32;
}

fn main() {
    let rest = |p| State { p, v: 0.0, a: 0.0 };
    let limits = Limits { v_max: 1.0, a_max: 4.0, j_max: 30.0 };
    let (mut input, mut stop) = (Joints { count: 3, ..Default::default() }, JointsLimits { count: 3, ..Default::default() });
    for (i, target) in [0.8, -0.3, 0.0].into_iter().enumerate() {
        let mode = if i < 2 { 0 } else { 3 }; // together, and independent
        input.joints[i] = Joint { mode, control: 0, current: rest(0.0), target: rest(target), limits };
        stop.limits[i] = Limits { v_max: 1.0, a_max: 8.0, j_max: 100.0 };
    }
    let (mut controller, mut output) = (JointsController::default(), JointsOutput::default());
    let mut joint = u32::MAX; // which one an error is about
    let (mut cycles, mut arrived) = (0, 0);
    // SAFETY: each pointer is to a whole value of the type that the header declares.
    unsafe {
        assert_eq!(motion_joints_controller_init(&mut controller, 0.001), 0);
        while output.finished == 0 || cycles <= 1500 {
            input.joints[2].target.p = f64::from(cycles) / 4096.0;
            if cycles == 1500 {
                assert_eq!(motion_joints_controller_stop(&mut controller, &stop, &mut joint), 0, "joint {joint}");
            }
            let status = motion_joints_controller_update(&mut controller, &input, &mut output, &mut joint);
            assert_eq!(status, 0, "joint {joint}");
            for i in 0..3 {
                input.joints[i].current = output.joints[i].state; // here a robot would be sent these
            }
            cycles += 1;
            if arrived == 0 && output.joints[0].finished == 1 && output.joints[1].finished == 1 {
                arrived = cycles;
            }
        }
    }
    print!("{cycles} {arrived}");
    for one in &output.joints[..3] {
        print!(" {:?} {:?} {:?}", one.state.p, one.state.v, one.state.a);
    }
    println!();
}
