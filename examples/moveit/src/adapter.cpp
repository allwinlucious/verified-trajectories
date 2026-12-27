#include <motion_moveit_adapter/smoothing.hpp>

#include <moveit/planning_interface/planning_response_adapter.hpp>
#include <moveit_msgs/msg/move_it_error_codes.hpp>
#include <pluginlib/class_list_macros.hpp>
#include <rclcpp/logging.hpp>

namespace motion_moveit_adapter
{
class JerkLimitedSmoothing : public planning_interface::PlanningResponseAdapter
{
public:
  std::string getDescription() const override
  {
    return "JerkLimitedSmoothing";
  }

  void adapt(const planning_scene::PlanningSceneConstPtr&, const planning_interface::MotionPlanRequest& request,
             planning_interface::MotionPlanResponse& response) const override
  {
    const rclcpp::Logger logger = rclcpp::get_logger("motion_moveit_adapter");
    if (!response.trajectory || !response.trajectory->getGroup())
    {
      RCLCPP_ERROR(logger, "There is no trajectory of a joint group to smooth.");
      response.error_code = moveit_msgs::msg::MoveItErrorCodes::INVALID_MOTION_PLAN;
      return;
    }
    // MotionPlanRequest.msg: outside (0, 1] a factor counts as 1.
    const auto factor = [](double value) { return value > 0 && value <= 1 ? value : 1.0; };
    const Limits limits = model_limits(*response.trajectory->getGroup(), factor(request.max_velocity_scaling_factor),
                                       factor(request.max_acceleration_scaling_factor));
    const double before = response.trajectory->getDuration();
    const Report report = smooth(*response.trajectory, limits);
    if (!report.error.empty())
    {
      RCLCPP_ERROR(logger, "The trajectory was not smoothed: %s", report.error.c_str());
      response.error_code = moveit_msgs::msg::MoveItErrorCodes::FAILURE;
      return;
    }
    if (report.stretched > 0)
      RCLCPP_WARN(logger, "%zu segments were slowed down to keep the limits: %.2f s instead of %.2f s.", report.stretched,
                  response.trajectory->getDuration(), before);
    response.error_code = moveit_msgs::msg::MoveItErrorCodes::SUCCESS;
  }
};
}  // namespace motion_moveit_adapter

PLUGINLIB_EXPORT_CLASS(motion_moveit_adapter::JerkLimitedSmoothing, planning_interface::PlanningResponseAdapter)
