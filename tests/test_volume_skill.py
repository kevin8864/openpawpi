import unittest
from unittest.mock import patch

from workspace.skills.volume_control import plugin


class TestVolumeControlSkill(unittest.TestCase):
    def test_set_and_adjust_volume_clamps(self):
        with patch.object(plugin, "_get_volume_pct", return_value=40), patch.object(
            plugin, "_set_volume_pct", return_value=(True, "pactl")
        ) as mock_set:
            res = plugin.handle("puppy_adjust_volume", {"delta": -15})
            self.assertTrue(res["ok"])
            self.assertEqual(res["volume_percent"], 25)
            mock_set.assert_called_with(25)

            res2 = plugin.handle("puppy_set_volume", {"percent": 150})
            self.assertTrue(res2["ok"])
            self.assertEqual(res2["volume_percent"], 100)
            mock_set.assert_called_with(100)


if __name__ == "__main__":
    unittest.main()
