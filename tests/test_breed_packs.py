import unittest

from workspace.skills.breed_packs.plugin import handle, puppy_list_breeds, puppy_set_breed


class TestBreedPacks(unittest.TestCase):
    def test_switch_corgi_cat_husky_and_list(self):
        r1 = puppy_set_breed("corgi")
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["breed"], "corgi")
        self.assertEqual(r1["rl_policy"], "rl_corgi_trot")

        r2 = handle("puppy_set_breed", {"breed": "猫咪"})
        self.assertEqual(r2["breed"], "cat")
        self.assertEqual(r2["rl_policy"], "rl_cat_prowl")

        r3 = handle("puppy_set_breed", {"breed": "哈士奇"})
        self.assertEqual(r3["breed"], "husky")
        self.assertEqual(r3["rl_policy"], "rl_husky_bound")

        lst = puppy_list_breeds()
        self.assertEqual(lst["active_breed"], "husky")
        self.assertEqual(set(lst["breeds"].keys()), {"default", "corgi", "cat", "husky"})


if __name__ == "__main__":
    unittest.main()
