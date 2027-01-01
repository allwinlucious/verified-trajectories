//! A 1 kHz control loop for three joints, through include/motion_joints_controller.h. The first two arrive together; the
//! third follows a target that moves in every cycle, which does not keep them from arriving. From the 1500th cycle on all of them
//! brake to rest.
#[repr(C)] #[derive(Clone, Copy, Default)] struct State { p: f64, v: f64, a: f64 }
#[repr(C)] #[derive(Clone, Copy, Default)] struct Limits { v_max: f64, a_max: f64, j_max: f64, v_min: f64, a_min: f64 }
#[repr(C)] #[derive(Clone, Copy, Default)]
struct Joint { mode: u32, control: u32, current: State, target: State, limits: Limits, tolerance: f64 }
#[repr(C)] struct JointsSettings { min_duration: f64, cycle: f64 }
#[repr(C)] #[derive(Clone, Copy)] struct Move { shared: u32, spare: u32, words: [u64; 41], lead: u32, down: u32, way: [u64; 6] }
impl Default for Move { fn default() -> Self { Move { shared: 0, spare: 0, words: [0; 41], lead: 0, down: 0, way: [0; 6] } } }
#[repr(C)] #[derive(Clone, Copy, Default)] struct JointHeld { joint: Joint, motion: Move, count: u64, passed_low: u64, passed_high: u64 }
#[repr(C)] #[derive(Default)] struct JointsHead { cycle: f64, mode: u64, size: u64, least: f64, whole: u64 }
#[repr(C)] #[derive(Clone, Copy, Default)] struct Output { state: State, time: f64, finished: u32, new_calculation: u32, jerk: f64 }
#[repr(C)] #[derive(Clone, Copy, Default)] struct JointPlace { now: JointHeld, next: JointHeld, answer: Output }
#[repr(C)] #[derive(Default)] struct JointsFlags { finished: u32, new_calculation: u32 }

#[link(name = "motion")]
extern "C" {
    fn motion_joints_controller_init(head: *mut JointsHead, places: *mut JointPlace, place_count: usize, cycle: f64) -> u32;
    fn motion_joints_controller_update(
        head: *mut JointsHead, places: *mut JointPlace, place_count: usize, joints: *const Joint, count: usize,
        settings: *const JointsSettings, out: *mut Output, out_count: usize, flags: *mut JointsFlags, joint: *mut u32,
    ) -> u32;
    fn motion_joints_controller_stop(
        head: *mut JointsHead, places: *mut JointPlace, place_count: usize, limits: *const Limits, limit_count: usize, joint: *mut u32,
    ) -> u32;
}

fn main() {
    let rest = |p| State { p, v: 0.0, a: 0.0 };
    let limits = Limits { v_max: 1.0, a_max: 4.0, j_max: 30.0, v_min: 0.0, a_min: 0.0 };
    let (mut joints, mut stop) = (Vec::new(), Vec::new());
    for (i, target) in [0.8, -0.3, 0.0].into_iter().enumerate() {
        let mode = if i < 2 { 0 } else { 3 }; // together, and independent
        joints.push(Joint { mode, control: 0, current: rest(0.0), target: rest(target), limits, tolerance: 0.0 });
        stop.push(Limits { v_max: 1.0, a_max: 8.0, j_max: 100.0, v_min: 0.0, a_min: 0.0 });
    }
    let (mut head, mut places) = (JointsHead::default(), vec![JointPlace::default(); joints.len()]);
    let (mut output, mut flags) = (vec![Output::default(); joints.len()], JointsFlags::default());
    let mut joint = u32::MAX; // which one an error is about
    let (mut cycles, mut arrived) = (0, 0);
    // SAFETY: each pointer is to whole values of the type that the header declares, as many as the length after it says.
    unsafe {
        assert_eq!(motion_joints_controller_init(&mut head, places.as_mut_ptr(), places.len(), 0.001), 0);
        while flags.finished == 0 || cycles <= 1500 {
            joints[2].target.p = f64::from(cycles) / 4096.0;
            if cycles == 1500 {
                let status = motion_joints_controller_stop(
                    &mut head, places.as_mut_ptr(), places.len(), stop.as_ptr(), stop.len(), &mut joint,
                );
                assert_eq!(status, 0, "joint {joint}");
            }
            let status = motion_joints_controller_update(
                &mut head, places.as_mut_ptr(), places.len(), joints.as_ptr(), joints.len(), std::ptr::null(),
                output.as_mut_ptr(), output.len(), &mut flags, &mut joint,
            );
            assert_eq!(status, 0, "joint {joint}");
            for (one, answer) in joints.iter_mut().zip(&output) {
                one.current = answer.state; // here a robot would be sent these
            }
            cycles += 1;
            if arrived == 0 && output[0].finished == 1 && output[1].finished == 1 {
                arrived = cycles;
            }
        }
    }
    print!("{cycles} {arrived}");
    for one in &output {
        print!(" {:?} {:?} {:?}", one.state.p, one.state.v, one.state.a);
    }
    println!();
}
