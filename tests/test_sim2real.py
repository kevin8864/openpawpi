"""Unit tests for Sim-to-Real PolicyRunner safety clamps and schema validation (zero PyTorch/MuJoCo deps)."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sim2real.policy_runner import (
    DEFAULT_STANDING_JOINTS,
    HARD_JOINT_MAX,
    HARD_JOINT_MIN,
    HARD_MAX_DELTA,
    PolicyRunner,
    validate_policy_json,
)


def _sample_policy(weight_val: float = 0.05) -> dict:
    return {
        "schema_version": 1,
        "robot_model": "puppypi_8dof",
        "skill_id": "test_trot",
        "control_hz": 25.0,
        "action_scale": 0.35,
        "nominal_joints": list(DEFAULT_STANDING_JOINTS),
        "safety_limits": {"joint_min": -1.0, "joint_max": 1.0, "max_delta_per_step": 0.2},
        "layers": [
            {"weight": [[weight_val] * 20 for _ in range(12)], "bias": [0.0] * 12, "activation": "tanh"},
            {"weight": [[weight_val] * 12 for _ in range(8)], "bias": [0.0] * 8, "activation": "linear"},
        ],
    }


class TestSim2RealPolicyRunner(unittest.TestCase):
    def test_valid_policy_and_slew_rate_clamping(self):
        pol = _sample_policy(weight_val=2.0)
        runner = PolicyRunner(pol)
        res = runner.safe_step([1.0] * 20)
        self.assertTrue(res["ok"])
        self.assertFalse(res["aborted"])
        self.assertEqual(len(res["joints"]), 8)
        for nom, target in zip(DEFAULT_STANDING_JOINTS, res["joints"]):
            self.assertLessEqual(abs(target - nom), 0.2 + 1e-6)
            self.assertGreaterEqual(target, -1.0)
            self.assertLessEqual(target, 1.0)

    def test_safety_guard_abort_recovers_to_standing(self):
        runner = PolicyRunner(_sample_policy(1.0))
        runner.safe_step([1.0] * 20)
        aborted = runner.safe_step([1.0] * 20, safety_check=lambda: False)
        self.assertFalse(aborted["ok"])
        self.assertTrue(aborted["aborted"])
        self.assertEqual(aborted["joints"], DEFAULT_STANDING_JOINTS)

    def test_calibration_offsets_and_scales_clamped_safely(self):
        cal = {"joint_offsets": [0.05] * 8, "joint_scales": [0.5] * 8}
        runner = PolicyRunner(_sample_policy(0.0), calibration=cal)
        res = runner.safe_step([0.0] * 20)
        self.assertTrue(res["ok"])
        self.assertAlmostEqual(res["joints"][0], DEFAULT_STANDING_JOINTS[0] + 0.05, places=4)
        for j in res["joints"]:
            self.assertGreaterEqual(j, HARD_JOINT_MIN)
            self.assertLessEqual(j, HARD_JOINT_MAX)

    def test_rejects_unsafe_or_malformed_policies(self):
        bad_nan = _sample_policy()
        bad_nan["layers"][0]["bias"][0] = float("nan")
        with self.assertRaises(ValueError):
            validate_policy_json(bad_nan)

        bad_act = _sample_policy()
        bad_act["layers"][0]["activation"] = "exec_evil"
        with self.assertRaises(ValueError):
            validate_policy_json(bad_act)

        bad_limits = _sample_policy()
        bad_limits["safety_limits"]["joint_max"] = HARD_JOINT_MAX + 1.0
        with self.assertRaises(ValueError):
            validate_policy_json(bad_limits)

        bad_delta = _sample_policy()
        bad_delta["safety_limits"]["max_delta_per_step"] = HARD_MAX_DELTA + 0.5
        with self.assertRaises(ValueError):
            validate_policy_json(bad_delta)

        bad_dim = copy.deepcopy(_sample_policy())
        bad_dim["layers"][1]["weight"] = bad_dim["layers"][1]["weight"][:4]
        bad_dim["layers"][1]["bias"] = bad_dim["layers"][1]["bias"][:4]
        with self.assertRaises(ValueError):
            validate_policy_json(bad_dim)


if __name__ == "__main__":
    unittest.main()
