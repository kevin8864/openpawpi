import unittest
from pathlib import Path

from skills_loader.loader import SkillManager
from workspace.skills.daily_joke.plugin import JOKES_EN, JOKES_ZH, handle, puppy_tell_joke


class TestDailyJokeSkill(unittest.TestCase):
    def test_loaded_by_skill_manager(self):
        skills_dir = Path(__file__).resolve().parents[1] / "workspace" / "skills"
        mgr = SkillManager(skills_dir)
        loaded = mgr.load_all()
        self.assertIn("daily_joke", loaded)
        tool_names = [t["name"] for t in mgr.tools()]
        self.assertIn("puppy_tell_joke", tool_names)

    def test_tell_joke_zh_and_en(self):
        zh = puppy_tell_joke("zh")
        self.assertTrue(zh["ok"])
        self.assertEqual(zh["lang"], "zh")
        self.assertIn(zh["joke"], JOKES_ZH)

        en = handle("puppy_tell_joke", {"lang": "en"})
        self.assertTrue(en["ok"])
        self.assertEqual(en["lang"], "en")
        self.assertIn(en["joke"], JOKES_EN)


if __name__ == "__main__":
    unittest.main()
