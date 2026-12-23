"""Boxes in the pick-and-place demos. Grasping is not simulated: while held, a box is drawn at the gripper."""
import mujoco
import numpy as np

from shared.scene import place_free_body, tool_position


def boxes_playback(boxes, tool, below, joints, set_joints):
    """Move events `pick NAME` and `place NAME` act when their move has arrived.

    `boxes` maps a name to its first position; `below` is the distance from the tool point to the box's centre.
    """
    def playback(model, data, timeline, t):
        positions, held = dict(boxes), None
        for begin, trajectory, move in zip(timeline.begin, timeline.trajectories, timeline.moves):
            if begin + trajectory.duration > t:
                break
            action, _, name = move.event.partition(" ")
            if action == "pick":
                held = name
            elif action == "place":
                saved = data.qpos.copy()
                set_joints(model, data, joints, move.target.position)
                mujoco.mj_kinematics(model, data)
                positions[name] = tool_position(data, tool) - [0, 0, below]
                data.qpos[:] = saved
                held = None
        mujoco.mj_kinematics(model, data)
        for name, position in positions.items():
            quaternion = (1, 0, 0, 0)
            if name == held:
                body = data.body(tool.body)
                axis = body.xmat.reshape(3, 3) @ np.array([0, 0, np.sign(tool.offset[2])])
                position = tool_position(data, tool) + below * axis
            place_free_body(model, data, name, position, quaternion)
    return playback
