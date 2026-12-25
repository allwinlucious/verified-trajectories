"""Joint positions for a point in space. Ordinary code: the planners get the joint positions it returns."""
import mujoco
import numpy as np

from shared.scene import Tool, ranges, set_joints


DOWN = np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]])


def point_down(model, tool: Tool, joints, home, target, seed):
    """Joint positions with the tool point at `target`, pointing down."""
    return reach(model, tool, joints, home, target, DOWN, seed)


def reach(model, tool: Tool, joints, home, target, wanted, seed, others=None):
    """Joint positions with the tool point at `target` and its body turned as the matrix `wanted`.

    Damped least squares, from `seed`. `others` is the position of all the model's joints, for those not in `joints`.
    """
    data, body = mujoco.MjData(model), model.body(tool.body).id
    if others is not None:
        data.qpos[:] = others
    set_joints(model, data, joints, seed)
    columns = [model.joint(j).dofadr[0] for j in joints]
    addresses = [model.joint(j).qposadr[0] for j in joints]
    linear, angular = np.zeros((3, model.nv)), np.zeros((3, model.nv))
    low, high = np.array(ranges(model, joints)).T
    for _ in range(500):
        mujoco.mj_kinematics(model, data)
        mujoco.mj_comPos(model, data)
        rotation = data.xmat[body].reshape(3, 3)
        point = data.xpos[body] + rotation @ tool.offset
        turn = 0.5 * sum(np.cross(rotation[:, i], wanted[:, i]) for i in range(3))
        error = np.concatenate([target - point, turn])
        if np.abs(error).max() < 1e-9:
            # Rounded, so that every machine asks the planner the same question and finds its recorded answer.
            return tuple(round(float(data.qpos[a]), 7) for a in addresses)
        mujoco.mj_jac(model, data, linear, angular, point, body)
        jacobian = np.vstack([linear, angular])[:, columns]
        step = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + 1e-6 * np.eye(6), error)
        # The spare direction pulls towards the home pose, which keeps the elbow in place.
        rest = np.array(home) - data.qpos[addresses]
        step += 0.2 * (rest - np.linalg.pinv(jacobian) @ (jacobian @ rest))
        data.qpos[addresses] = np.clip(data.qpos[addresses] + step, low + 0.02, high - 0.02)
    raise ValueError(f"no joint positions found for {target}")
