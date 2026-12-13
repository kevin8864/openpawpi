"""Safe, zero-PyTorch MLP policy inference runner for Raspberry Pi 5 & Mock simulation."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

MAX_PARAMS = 65536
HARD_JOINT_MIN = -1.1
HARD_JOINT_MAX = 1.1
HARD_MAX_DELTA = 0.25
ALLOWED_ACTIVATIONS = {"tanh", "relu", "linear"}
DEFAULT_STANDING_JOINTS = [0.35, -0.70, 0.35, -0.70, 0.35, -0.70, 0.35, -0.70]


def validate_policy_json(data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a Motion Policy Pack JSON file against strict hardware safety & schema rules."""
    if not isinstance(data, dict):
        raise ValueError("policy must be a JSON object")
    if data.get("schema_version") != 1:
        raise ValueError("schema_version must equal 1")
    if data.get("robot_model") != "puppypi_8dof":
        raise ValueError("robot_model must be 'puppypi_8dof'")
    layers = data.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ValueError("layers must be a non-empty list")

    total_params = 0
    prev_out: Optional[int] = None
    for idx, layer in enumerate(layers):
        if not isinstance(layer, dict):
            raise ValueError(f"layer {idx} must be an object")
        act = layer.get("activation", "tanh")
        if act not in ALLOWED_ACTIVATIONS:
            raise ValueError(f"unsupported activation '{act}' in layer {idx}")
        w = layer.get("weight")
        b = layer.get("bias")
        if not isinstance(w, list) or not w or not isinstance(b, list) or len(w) != len(b):
            raise ValueError(f"layer {idx} weight/bias shape mismatch")
        in_dim = len(w[0]) if isinstance(w[0], list) else 0
        if in_dim == 0:
            raise ValueError(f"layer {idx} empty weight row")
        if prev_out is not None and in_dim != prev_out:
            raise ValueError(f"layer {idx} input dim {in_dim} != previous output dim {prev_out}")
        for row in w:
            if not isinstance(row, list) or len(row) != in_dim:
                raise ValueError(f"layer {idx} ragged weight matrix")
            for v in row:
                if not isinstance(v, (int, float)) or not math.isfinite(v):
                    raise ValueError(f"layer {idx} contains non-finite weight")
            total_params += in_dim
        for v in b:
            if not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"layer {idx} contains non-finite bias")
        total_params += len(b)
        if total_params > MAX_PARAMS:
            raise ValueError(f"policy exceeds max parameter cap ({MAX_PARAMS})")
        prev_out = len(b)

    if prev_out != 8:
        raise ValueError(f"final output dimension must be 8 (8-DOF PuppyPi), got {prev_out}")

    limits = data.get("safety_limits") or {}
    jmin = float(limits.get("joint_min", HARD_JOINT_MIN))
    jmax = float(limits.get("joint_max", HARD_JOINT_MAX))
    max_delta = float(limits.get("max_delta_per_step", HARD_MAX_DELTA))
    if not (math.isfinite(jmin) and math.isfinite(jmax) and math.isfinite(max_delta)):
        raise ValueError("safety_limits must be finite numbers")
    if jmin < HARD_JOINT_MIN or jmax > HARD_JOINT_MAX or jmin >= jmax:
        raise ValueError(f"joint limits [{jmin}, {jmax}] exceed hardware safe bounds [{HARD_JOINT_MIN}, {HARD_JOINT_MAX}]")
    if max_delta <= 0 or max_delta > HARD_MAX_DELTA:
        raise ValueError(f"max_delta_per_step {max_delta} must be in (0, {HARD_MAX_DELTA}]")
    return data


class PolicyRunner:
    """Executes validated pure-Python/NumPy MLP policies with servo clamping, slew-rate & SafetyGuard."""

    def __init__(self, policy_data: Dict[str, Any], calibration: Optional[Dict[str, Any]] = None):
        self.policy = validate_policy_json(policy_data)
        self.layers = self.policy["layers"]
        self.obs_dim = len(self.layers[0]["weight"][0])
        self.action_scale = float(self.policy.get("action_scale", 0.35))
        self.nominal = list(self.policy.get("nominal_joints", DEFAULT_STANDING_JOINTS))
        limits = self.policy.get("safety_limits") or {}
        self.joint_min = max(HARD_JOINT_MIN, float(limits.get("joint_min", HARD_JOINT_MIN)))
        self.joint_max = min(HARD_JOINT_MAX, float(limits.get("joint_max", HARD_JOINT_MAX)))
        self.max_delta = min(HARD_MAX_DELTA, float(limits.get("max_delta_per_step", HARD_MAX_DELTA)))
        self.control_hz = float(self.policy.get("control_hz", 25.0))
        self.joint_offsets = [0.0] * 8
        self.joint_scales = [1.0] * 8
        if isinstance(calibration, dict):
            offs = calibration.get("joint_offsets")
            if isinstance(offs, list) and len(offs) == 8 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in offs):
                self.joint_offsets = [max(-0.25, min(0.25, float(v))) for v in offs]
            scales = calibration.get("joint_scales")
            if isinstance(scales, list) and len(scales) == 8 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in scales):
                self.joint_scales = [max(0.2, min(1.2, float(v))) for v in scales]
        self._last_targets = list(self.nominal)

    @classmethod
    def from_file(cls, path: Path | str, calibration_path: Path | str | None = None) -> "PolicyRunner":
        cal = None
        if calibration_path and Path(calibration_path).is_file():
            cal = json.loads(Path(calibration_path).read_text(encoding="utf-8"))
        return cls(json.loads(Path(path).read_text(encoding="utf-8")), calibration=cal)

    def reset(self) -> List[float]:
        self._last_targets = list(self.nominal)
        return list(self._last_targets)

    def raw_action(self, obs: List[float]) -> List[float]:
        if len(obs) != self.obs_dim:
            raise ValueError(f"expected obs dim {self.obs_dim}, got {len(obs)}")
        x = [float(v) if math.isfinite(v) else 0.0 for v in obs]
        for layer in self.layers:
            w, b, act = layer["weight"], layer["bias"], layer.get("activation", "tanh")
            out = []
            for row, bias in zip(w, b):
                val = bias + sum(wi * xi for wi, xi in zip(row, x))
                if act == "tanh":
                    val = math.tanh(val)
                elif act == "relu":
                    val = val if val > 0.0 else 0.0
                out.append(val)
            x = out
        return x

    def safe_step(self, obs: List[float], safety_check: Optional[Callable[[], bool]] = None) -> Dict[str, Any]:
        """Compute next safe 8-DOF joint targets with clamping, slew-rate limit, and SafetyGuard abort."""
        if safety_check is not None and not safety_check():
            recovered = self.reset()
            return {"ok": False, "aborted": True, "reason": "SafetyGuard triggered", "joints": recovered}
        raw = self.raw_action(obs)
        targets = []
        for i in range(8):
            desired = self.nominal[i] + math.tanh(raw[i]) * self.action_scale * self.joint_scales[i] + self.joint_offsets[i]
            # Slew-rate limit to protect servos from violent snaps
            delta = max(-self.max_delta, min(self.max_delta, desired - self._last_targets[i]))
            clamped = max(self.joint_min, min(self.joint_max, self._last_targets[i] + delta))
            targets.append(round(clamped, 5))
        self._last_targets = targets
        return {"ok": True, "aborted": False, "joints": targets}
