"""Unit tests for Official Template Skill #2: weather_lookup."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from skills_loader.loader import SkillPluginManager
from skills_loader.manifest import validate_manifest


def _load_weather_module():
    plugin_path = ROOT / "workspace" / "skills" / "weather_lookup" / "plugin.py"
    spec = importlib.util.spec_from_file_location("weather_lookup_plugin", plugin_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestWeatherSkill(unittest.TestCase):
    def test_manifest_valid_and_loaded_by_manager(self):
        skill_dir = ROOT / "workspace" / "skills" / "weather_lookup"
        data = json.loads((skill_dir / "skill.json").read_text(encoding="utf-8"))
        validated = validate_manifest(data, skill_dir)
        self.assertEqual(validated["id"], "weather_lookup")
        self.assertIn("network", validated["permissions"])

        mgr = SkillPluginManager(ROOT / "workspace")
        mgr.reload()
        self.assertTrue(mgr.has_tool("weather_get_current"))

    def test_weather_lookup_success_and_conversions(self):
        mod = _load_weather_module()

        def fake_get_json(url, timeout=10.0):
            if "geocoding-api" in url:
                return {"results": [{"name": "Chicago", "admin1": "Illinois", "country": "United States", "latitude": 41.88, "longitude": -87.63}]}
            return {
                "current": {"temperature_2m": 0.0, "apparent_temperature": -5.0, "relative_humidity_2m": 65, "weather_code": 71, "wind_speed_10m": 18.0},
                "daily": {"temperature_2m_max": [2.0], "temperature_2m_min": [-6.0], "precipitation_probability_max": [70]},
            }

        with patch.object(mod, "_get_json", side_effect=fake_get_json):
            res = mod.weather_get_current("Chicago")
        self.assertTrue(res["ok"])
        self.assertEqual(res["city"], "Chicago")
        self.assertEqual(res["condition"], "Slight snow")
        self.assertEqual(res["temp_c"], 0.0)
        self.assertEqual(res["temp_f"], 32.0)
        self.assertEqual(res["precip_prob_pct"], 70)

    def test_weather_city_not_found_and_offline(self):
        mod = _load_weather_module()
        with patch.object(mod, "_get_json", return_value={"results": []}):
            res = mod.weather_get_current("Atlantis999")
        self.assertFalse(res["ok"])
        self.assertIn("not found", res["error"].lower())

        with patch.object(mod, "_get_json", side_effect=OSError("network unreachable")):
            res2 = mod.weather_get_current("Chicago")
        self.assertFalse(res2["ok"])
        self.assertIn("unavailable", res2["error"].lower())


if __name__ == "__main__":
    unittest.main()
