-- Prints the axioms each main theorem depends on. CI fails if any of them is `sorryAx`.
import Trajectories

#print axioms Trajectories.Velocity1D.fastest_isLeast
#print axioms Trajectories.Velocity1D.withDuration_within_iff
#print axioms Trajectories.Velocity1D.withDuration_reaches
#print axioms Trajectories.Position1D.fastest_isLeast
#print axioms Trajectories.Position1D.exists_moves_iff
#print axioms Trajectories.Sync.allMove_isLeast
#print axioms Trajectories.Jerk1D.fastest_isLeast
#print axioms Trajectories.Jerk1D.exists_changes_iff
#print axioms Trajectories.Brake.exists_stop
#print axioms Trajectories.Blend.lower_bound
#print axioms Trajectories.Blend.turnRate_isLeast
#print axioms Trajectories.Blend.radius_isLeast
#print axioms Trajectories.PositionJerk1D.fastest_isLeast
#print axioms Trajectories.Blend.turnRate_isLeast2
#print axioms Trajectories.Blend.radius_isLeast2
#print axioms Trajectories.Brake.Stops.allowed
#print axioms Trajectories.Brake.optimal_stop
#print axioms Trajectories.BrakeN.all_stop
#print axioms Trajectories.Blend.turnRate_short_isLeast
