import json
import unittest
from pathlib import Path

from skills_loader.loader import SkillPluginManager
from skills_loader.manifest import validate_manifest
from workspace.skills.daily_joke.plugin import JOKES_EN, JOKES_ZH, handle, joke_tell_daily


class TestDailyJokeSkill(unittest.TestCase):
    def test_manifest_valid_and_loaded_by_manager(self):
        root = Path(__file__).resolve().parents[1]
        skill_dir = root / "workspace" / "skills" / "daily_joke"
        data = json.loads((skill_dir / "skill.json").read_text(encoding="utf-8"))
        validated = validate_manifest(data, skill_dir)
        self.assertEqual(validated["id"], "daily_joke")
        mgr = SkillPluginManager(root / "workspace")
        mgr.reload()
        self.assertTrue(mgr.has_tool("joke_tell_daily"))

    def test_tell_joke_zh_and_en(self):
        zh = joke_tell_daily("zh")
        self.assertTrue(zh["ok"])
        self.assertEqual(zh["lang"], "zh")
        self.assertIn(zh["joke"], JOKES_ZH)

        en = handle("joke_tell_daily", {"lang": "en"})
        self.assertTrue(en["ok"])
        self.assertEqual(en["lang"], "en")
        self.assertIn(en["joke"], JOKES_EN)


if __name__ == "__main__":
    unittest.main()
