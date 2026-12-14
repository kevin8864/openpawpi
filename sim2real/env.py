"""Gymnasium + MuJoCo 8-DOF PuppyPi Stable Trot environment."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import gymnasium as gym
import mujoco
import numpy as np

from .policy_runner import DEFAULT_STANDING_JOINTS, HARD_JOINT_MAX, HARD_JOINT_MIN

MODEL_XML = Path(__file__).resolve().parent / "models" / "puppypi.xml"


class PuppyPiTrotEnv(gym.Env):
    """8-DOF PuppyPi MuJoCo environment supporting multiple RL locomotion tasks (trot, dash_jump)."""

    metadata = {"render_modes": ["rgb_array"], "render_fps": 25}

    def __init__(
        self,
        render_mode: Optional[str] = None,
        max_steps: int = 250,
        frame_skip: int = 10,
        task: str = "trot",
        domain_randomize: bool = False,
        weak_leg: Optional[str] = None,
    ):
        super().__init__()
        if task not in ("trot", "dash_jump", "push_recovery", "corgi_trot", "cat_prowl", "husky_bound"):
            raise ValueError(f"Unsupported task: {task}")
        if weak_leg is not None and weak_leg not in ("lf", "rf", "lb", "rb"):
            raise ValueError(f"Unsupported weak_leg: {weak_leg}")
        self.task = task
        self.domain_randomize = domain_randomize
        self.weak_leg = weak_leg
        self.model = mujoco.MjModel.from_xml_path(str(MODEL_XML))
        self.data = mujoco.MjData(self.model)
        self.render_mode = render_mode
        self.max_steps = max_steps
        self.frame_skip = frame_skip  # 10 * 0.004s = 0.04s -> 25 Hz control
        self.nominal = np.asarray(DEFAULT_STANDING_JOINTS, dtype=np.float32)
        self.action_scale = {
            "dash_jump": 0.70,
            "husky_bound": 0.56,
            "push_recovery": 0.50,
            "corgi_trot": 0.42,
            "cat_prowl": 0.36,
        }.get(task, 0.45)
        self._renderer = None
        self._step_count = 0
        self._last_action = np.zeros(8, dtype=np.float32)
        self._foot_ids = [mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, n) for n in ("lf_foot", "rf_foot", "lb_foot", "rb_foot")]
        self._base_mass = self.model.body_mass.copy()
        self._base_friction = self.model.geom_friction.copy()
        self._base_force = self.model.actuator_forcerange.copy()
        self._joint_offset = np.zeros(8, dtype=np.float32)
        self._joint_gain = np.ones(8, dtype=np.float32)

        self.observation_space = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(20,), dtype=np.float32)
        self.action_space = gym.spaces.Box(low=-1.0, high=1.0, shape=(8,), dtype=np.float32)

    def _quat_to_roll_pitch(self) -> Tuple[float, float]:
        w, x, y, z = self.data.qpos[3:7]
        roll = math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
        sinp = max(-1.0, min(1.0, 2.0 * (w * y - z * x)))
        pitch = math.asin(sinp)
        return roll, pitch

    def _get_obs(self) -> np.ndarray:
        qpos = self.data.qpos[7:15] - self.nominal
        qvel = self.data.qvel[6:14] * 0.1
        roll, pitch = self._quat_to_roll_pitch()
        freq = {
            "dash_jump": 0.8,
            "corgi_trot": 3.2,
            "cat_prowl": 1.6,
            "husky_bound": 2.6,
        }.get(self.task, 2.2)
        phase = 2.0 * math.pi * (self._step_count * 0.04) * freq
        return np.concatenate([qpos, qvel, [roll, pitch, math.sin(phase), math.cos(phase)]]).astype(np.float32)

    def reset(self, *, seed: Optional[int] = None, options: Optional[Dict[str, Any]] = None):
        super().reset(seed=seed)
        self.model.body_mass[:] = self._base_mass
        self.model.geom_friction[:] = self._base_friction
        self.model.actuator_forcerange[:] = self._base_force
        self._joint_offset = np.zeros(8, dtype=np.float32)
        self._joint_gain = np.ones(8, dtype=np.float32)

        if self.domain_randomize:
            self._joint_offset = self.np_random.uniform(-0.06, 0.06, size=8).astype(np.float32)
            self._joint_gain = self.np_random.uniform(0.75, 1.05, size=8).astype(np.float32)
            self.model.body_mass[1] = self._base_mass[1] * float(self.np_random.uniform(0.88, 1.12))
            self.model.geom_friction[0, 0] = self._base_friction[0, 0] * float(self.np_random.uniform(0.7, 1.35))
            torque_scale = self.np_random.uniform(0.75, 1.0, size=(8, 1))
            self.model.actuator_forcerange[:] = self._base_force * torque_scale

        if self.weak_leg is not None:
            leg_idx = {"lf": (0, 1), "rf": (2, 3), "lb": (4, 5), "rb": (6, 7)}[self.weak_leg]
            for idx in leg_idx:
                self.model.actuator_forcerange[idx] = self._base_force[idx] * 0.5
                self._joint_gain[idx] *= 0.65

        mujoco.mj_resetData(self.model, self.data)
        self.data.qpos[2] = 0.132
        self.data.qpos[7:15] = self.nominal + self.np_random.uniform(-0.03, 0.03, size=8)
        self.data.ctrl[:] = self.nominal
        mujoco.mj_forward(self.model, self.data)
        self._step_count = 0
        self._last_action = np.zeros(8, dtype=np.float32)
        return self._get_obs(), {}

    def step(self, action: np.ndarray):
        act = np.clip(np.asarray(action, dtype=np.float32), -1.0, 1.0)
        targets = np.clip(self.nominal + act * self.action_scale * self._joint_gain + self._joint_offset, HARD_JOINT_MIN, HARD_JOINT_MAX)
        x_before = float(self.data.qpos[0])
        self.data.ctrl[:] = targets
        # Apply periodic dramatic knockdown-level shove impulses in push_recovery task
        self.data.xfrc_applied[:] = 0.0
        if self.task == "push_recovery" and self._step_count > 12 and self._step_count % 36 == 0:
            sign = 1.0 if (self._step_count // 36) % 2 == 0 else -1.0
            self.data.qvel[0] += sign * float(self.np_random.uniform(0.95, 1.35))
            self.data.qvel[4] += sign * float(self.np_random.uniform(4.8, 6.5))
        for _ in range(self.frame_skip):
            mujoco.mj_step(self.model, self.data)
        self._step_count += 1

        x_after = float(self.data.qpos[0])
        dt = self.frame_skip * self.model.opt.timestep
        fwd_vel = (x_after - x_before) / dt
        y_drift = abs(float(self.data.qpos[1]))
        height = float(self.data.qpos[2])
        roll, pitch = self._quat_to_roll_pitch()

        # Task-specific reward shaping
        smooth_pen = float(np.sum((act - self._last_action) ** 2))
        energy_pen = float(np.sum(act ** 2))
        upright = math.exp(-3.0 * (roll * roll + pitch * pitch))
        if self.task == "push_recovery":
            ang_vel_sq = float(np.sum(self.data.qvel[3:6] ** 2))
            stay_center = math.exp(-3.0 * (x_after * x_after + y_drift * y_drift))
            height_ok = math.exp(-50.0 * ((height - 0.128) ** 2))
            reward = (
                1.6 * math.exp(-5.0 * (roll * roll + pitch * pitch))
                + 1.2 * height_ok
                + 0.6 * stay_center
                - 0.06 * ang_vel_sq
                - 0.06 * smooth_pen
                - 0.02 * energy_pen
            )
            fallen = height < 0.065 or abs(roll) > 0.90 or abs(pitch) > 0.90
        elif self.task == "dash_jump":
            z_vel = float(self.data.qvel[2])
            foot_heights = [float(self.data.geom_xpos[gid][2]) for gid in self._foot_ids]
            min_foot_clearance = max(0.0, min(foot_heights) - 0.011)  # clear air under lowest foot (m)
            cycle = ((self._step_count * 0.04) * 0.8) % 1.0
            if cycle < 0.42:
                # Phase 1: Crouch low to load legs
                phase_reward = 2.0 * math.exp(-120.0 * ((height - 0.082) ** 2))
            elif cycle < 0.82:
                # Phase 2: Explosive launch & 4-feet-airborne flight
                air_bonus = (8.0 + 180.0 * min_foot_clearance) if min_foot_clearance > 0.012 else 0.0
                phase_reward = (
                    max(0.0, height - 0.135) * 35.0
                    + max(0.0, z_vel) * 4.0
                    + air_bonus
                    + 1.5 * max(0.0, fwd_vel)
                )
            else:
                # Phase 3: Soft upright landing
                phase_reward = 1.5 * upright + 0.8 * math.exp(-60.0 * ((height - 0.125) ** 2))
            reward = (
                phase_reward
                + 0.45 * upright
                - 0.15 * y_drift
                - 0.015 * smooth_pen
                - 0.008 * energy_pen
            )
            fallen = height < 0.045 or abs(roll) > 1.05 or abs(pitch) > 1.15
        elif self.task == "corgi_trot":
            # Low short-leg stance (height ~0.105m) + rapid cute trot + subtle playful hip wiggle
            low_stance = math.exp(-90.0 * ((height - 0.105) ** 2))
            wiggle = math.exp(-80.0 * ((abs(roll) - 0.07) ** 2))
            reward = (
                3.0 * fwd_vel
                + 0.75 * low_stance
                + 0.35 * wiggle
                + 0.45 * math.exp(-4.0 * (pitch * pitch))
                - 0.25 * y_drift
                - 0.04 * smooth_pen
                - 0.015 * energy_pen
            )
            fallen = height < 0.055 or abs(roll) > 0.75 or abs(pitch) > 0.75
        elif self.task == "cat_prowl":
            # Ultra-steady feline glide: heavily penalize vertical bounce & roll/pitch shake
            z_vel = float(self.data.qvel[2])
            glide_level = math.exp(-12.0 * (roll * roll + pitch * pitch))
            height_ok = math.exp(-60.0 * ((height - 0.122) ** 2))
            reward = (
                2.6 * fwd_vel
                + 0.90 * glide_level
                + 0.55 * height_ok
                - 0.65 * (z_vel * z_vel)
                - 0.30 * y_drift
                - 0.08 * smooth_pen
                - 0.02 * energy_pen
            )
            fallen = height < 0.065 or abs(roll) > 0.65 or abs(pitch) > 0.65
        elif self.task == "husky_bound":
            # Energetic high-step lively stride with strong forward speed & foot lift
            foot_heights = [float(self.data.geom_xpos[gid][2]) for gid in self._foot_ids]
            max_lift = max(0.0, max(foot_heights) - 0.012)
            height_ok = math.exp(-35.0 * ((height - 0.132) ** 2))
            reward = (
                3.6 * fwd_vel
                + 6.5 * min(0.045, max_lift)
                + 0.50 * upright
                + 0.40 * height_ok
                - 0.20 * y_drift
                - 0.03 * smooth_pen
                - 0.012 * energy_pen
            )
            fallen = height < 0.060 or abs(roll) > 0.85 or abs(pitch) > 0.85
        else:
            height_bonus = math.exp(-40.0 * ((height - 0.125) ** 2))
            reward = (
                3.2 * fwd_vel
                + 0.35 * upright
                + 0.25 * height_bonus
                - 0.25 * y_drift
                - 0.05 * smooth_pen
                - 0.02 * energy_pen
            )
            fallen = height < 0.065 or abs(roll) > 0.85 or abs(pitch) > 0.85
        self._last_action = act

        terminated = bool(fallen)
        if fallen:
            reward -= 2.5
        truncated = self._step_count >= self.max_steps
        foot_heights = [float(self.data.geom_xpos[gid][2]) for gid in self._foot_ids]
        min_foot_clear_cm = max(0.0, (min(foot_heights) - 0.011) * 100.0)
        info = {
            "x": x_after,
            "fwd_vel": fwd_vel,
            "height": height,
            "min_foot_clear_cm": min_foot_clear_cm,
            "roll": roll,
            "pitch": pitch,
        }
        return self._get_obs(), float(reward), terminated, truncated, info

    def render(self):
        if self.render_mode != "rgb_array":
            return None
        if self._renderer is None:
            self._renderer = mujoco.Renderer(self.model, height=240, width=320)
        self._renderer.update_scene(self.data, camera="side_cam")
        return self._renderer.render()

    def close(self):
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None
