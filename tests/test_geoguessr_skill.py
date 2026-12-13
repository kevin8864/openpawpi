import json
import unittest
from pathlib import Path

from skills_loader import SkillPluginManager


class GeoGuessrSkillTests(unittest.TestCase):
    def setUp(self):
        self.manager = SkillPluginManager("workspace/skills")
        self.assertNotIn("geoguessr_area_code", self.manager.errors)
        self.manager.call_tool("geo_reset", {})

    def call(self, name, args=None):
        return self.manager.call_tool(name, args or {})

    def test_manifest(self):
        data = json.loads(Path("workspace/skills/geoguessr_area_code/skill.json").read_text())
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["id"], "geoguessr_area_code")
        for key in ("name", "version", "description", "author", "permissions", "tags", "entrypoints", "min_openpawpi_version"):
            self.assertIn(key, data)

    def test_game_flow_and_manager(self):
        q = self.call("geo_new_question", {"mode": "code_to_place", "seed": 1})
        self.assertIn("question", q)
        self.assertTrue(self.call("geo_hint", {})["hint"])
        self.assertTrue(self.call("geo_check_answer", {"answer": q["city"]})["correct"])
        q = self.call("geo_new_question", {"mode": "place_to_code", "seed": 1})
        self.assertIn("area code", q["question"])

    def test_alias_wrong_streak_and_moonwalk(self):
        q = self.call("geo_new_question", {"seed": 1})
        self.assertTrue(self.call("geo_check_answer", {"answer": q["city"]})["correct"])
        self.call("geo_new_question", {"seed": 1})
        self.call("geo_check_answer", {"answer": "wrong"})
        self.assertEqual(self.call("geo_score", {})["streak"], 0)
        for _ in range(3):
            q = self.call("geo_new_question", {"seed": 1})
            result = self.call("geo_check_answer", {"answer": q["city"]})
        self.assertEqual(result["celebrate_action"], "moonwalk")

    def test_reset(self):
        self.call("geo_new_question", {"seed": 1})
        self.call("geo_check_answer", {"answer": "New York City"})
        self.call("geo_reset", {})
        self.assertEqual(self.call("geo_score", {})["total_played"], 0)

    def test_full_us_database_and_difficulty_tiers(self):
        data = json.loads(Path("workspace/skills/geoguessr_area_code/area_codes.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data), 330)
        self.assertEqual(len({r["state"] for r in data}), 51)
        self.assertEqual(len({r["code"] for r in data}), len(data))
        for tier in ("easy", "medium", "hard", "all"):
            q = self.call("geo_new_question", {"difficulty": tier, "seed": 42})
            self.assertTrue(q["success"])
            self.assertEqual(q["difficulty"], tier)
            self.assertTrue(self.call("geo_check_answer", {"answer": q["state_name"]})["correct"])
        self.assertFalse(self.call("geo_new_question", {"difficulty": "impossible"})["success"])

    def test_errors_and_mode_validation_and_consumption(self):
        self.assertFalse(self.call("geo_hint", {})["success"])
        self.assertFalse(self.call("geo_check_answer", {"answer": "Chicago"})["success"])
        q = self.call("geo_new_question", {"mode": "place_to_code", "seed": 1})
        self.assertFalse(self.call("geo_check_answer", {"answer": "Chicago"})["correct"])
        q = self.call("geo_new_question", {"mode": "code_to_place", "seed": 1})
        self.assertFalse(self.call("geo_check_answer", {"answer": q["code"]})["correct"])
        q = self.call("geo_new_question", {"mode": "code_to_place", "seed": 1})
        first = self.call("geo_check_answer", {"answer": q["city"]})
        second = self.call("geo_check_answer", {"answer": q["city"]})
        self.assertTrue(first["correct"])
        self.assertFalse(second["success"])
        self.assertEqual(self.call("geo_score", {})["total_played"], 3)


if __name__ == "__main__":
    unittest.main()
