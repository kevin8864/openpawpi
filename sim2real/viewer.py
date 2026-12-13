"""Interactive 3D MuJoCo viewer for OpenPawPi (Mac: run with `mjpython -m sim2real.viewer`)."""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

import mujoco
import mujoco.viewer
import numpy as np

from .env import MODEL_XML
from .policy_runner import DEFAULT_STANDING_JOINTS, HARD_JOINT_MAX, HARD_JOINT_MIN, PolicyRunner


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive 3D MuJoCo PuppyPi viewer")
    parser.add_argument("--policy", default=None, help="Optional path to trained policy.json to run live")
    args = parser.parse_args()

    model = mujoco.MjModel.from_xml_path(str(MODEL_XML))
    data = mujoco.MjData(model)
    nominal = np.asarray(DEFAULT_STANDING_JOINTS, dtype=np.float32)
    data.qpos[2] = 0.132
    data.qpos[7:15] = nominal
    data.ctrl[:] = nominal
    mujoco.mj_forward(model, data)

    runner = PolicyRunner.from_file(args.policy) if args.policy and Path(args.policy).is_file() else None
    step_count = 0
    print("🐕 OpenPawPi 3D MuJoCo Viewer running! Drag with mouse to orbit, Ctrl+Right-Click to push the robot.")

    with mujoco.viewer.launch_passive(model, data) as viewer:
        while viewer.is_running():
            t0 = time.time()
            if runner is not None:
                qpos = data.qpos[7:15] - nominal
                qvel = data.qvel[6:14] * 0.1
                w, x, y, z = data.qpos[3:7]
                roll = math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
                pitch = math.asin(max(-1.0, min(1.0, 2.0 * (w * y - z * x))))
                freq = 0.8 if runner.policy.get("task") == "dash_jump" else 2.2
                phase = 2.0 * math.pi * (step_count * 0.04) * freq
                obs = np.concatenate([qpos, qvel, [roll, pitch, math.sin(phase), math.cos(phase)]]).tolist()
                act = np.tanh(np.asarray(runner.raw_action(obs), dtype=np.float32))
                data.ctrl[:] = np.clip(nominal + act * runner.action_scale, HARD_JOINT_MIN, HARD_JOINT_MAX)
            else:
                # Gentle idle breathing/standing stance
                phase = 2.0 * math.pi * (step_count * 0.04) * 0.6
                data.ctrl[:] = nominal + 0.04 * math.sin(phase)
            for _ in range(10):
                mujoco.mj_step(model, data)
            step_count += 1
            viewer.sync()
            sleep_for = 0.04 - (time.time() - t0)
            if sleep_for > 0:
                time.sleep(sleep_for)


if __name__ == "__main__":
    main()
