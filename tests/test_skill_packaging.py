import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from skills_loader.manifest import validate_manifest
from skills_loader.installer import SkillInstaller


def manifest(**overrides):
    d = {
        "schema_version": 1,
        "id": "demo_skill",
        "name": "Demo",
        "version": "1.2.3",
        "description": "A demo skill",
        "author": "Test Author",
    }
    d.update(overrides)
    return d


class ManifestTests(unittest.TestCase):
    def test_valid_manifest_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "SKILL.md").write_text("demo", encoding="utf-8")
            result = validate_manifest(manifest(), root)
            self.assertEqual(result["permissions"], [])
            self.assertEqual(result["entrypoints"]["prompt"], "SKILL.md")
            self.assertEqual(result["entrypoints"]["plugin"], "plugin.py")

    def test_bad_id(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                validate_manifest(manifest(id="Bad-ID"), Path(td))

    def test_unknown_permission(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                validate_manifest(manifest(permissions=["camera"]), Path(td))

    def test_bad_semver(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                validate_manifest(manifest(version="1.0"), Path(td))

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target = root / "target"
            target.write_text("x", encoding="utf-8")
            (root / "link").symlink_to(target)
            with self.assertRaises(ValueError):
                validate_manifest(manifest(), root)

    def test_entrypoint_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                validate_manifest(manifest(entrypoints={"plugin": "../plugin.py"}), Path(td))


class InstallerTests(unittest.TestCase):
    def _skill(self, root, skill_id="demo_skill", valid=True):
        skill = Path(root) / skill_id
        skill.mkdir(parents=True)
        data = manifest(id=skill_id)
        if not valid:
            data["version"] = "invalid"
        (skill / "skill.json").write_text(json.dumps(data), encoding="utf-8")
        (skill / "SKILL.md").write_text("demo", encoding="utf-8")
        return skill

    def test_local_install_duplicate_list_remove(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self._skill(root)
            workspace = root / "workspace"
            installer = SkillInstaller(workspace)
            result = installer.install(str(source))
            self.assertEqual(result["id"], "demo_skill")
            self.assertTrue((workspace / "skills/demo_skill/skill.json").is_file())
            with self.assertRaises(ValueError):
                installer.install(str(source))
            self.assertEqual([x["id"] for x in installer.list_installed()], ["demo_skill"])
            self.assertEqual(installer.remove("demo_skill")["removed"], True)
            self.assertFalse((workspace / "skills/demo_skill").exists())

    def test_git_install_records_commit(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self._skill(root, "git_skill")
            repo = root / "repo.git"
            subprocess.run(["git", "init", "--bare", str(repo)], check=True, capture_output=True)
            work = root / "work"
            subprocess.run(["git", "clone", str(repo), str(work)], check=True, capture_output=True)
            for item in source.iterdir():
                target = work / item.name
                if item.is_dir():
                    import shutil
                    shutil.copytree(item, target)
                else:
                    target.write_bytes(item.read_bytes())
            subprocess.run(["git", "-C", str(work), "checkout", "-b", "main"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(work), "add", "."], check=True)
            subprocess.run(["git", "-C", str(work), "-c", "user.email=test@example.com", "-c", "user.name=Test", "commit", "-m", "skill"], check=True, capture_output=True)
            expected = subprocess.check_output(["git", "-C", str(work), "rev-parse", "HEAD"], text=True).strip()
            subprocess.run(["git", "-C", str(work), "push", "-u", "origin", "main"], check=True, capture_output=True)
            subprocess.run(["git", "--git-dir", str(repo), "symbolic-ref", "HEAD", "refs/heads/main"], check=True)
            installer = SkillInstaller(root / "workspace")
            installer.install("file://" + str(repo))
            meta = json.loads((root / "workspace/skills/git_skill/.install_meta.json").read_text())
            self.assertEqual(meta["commit"], expected)

    def test_invalid_install_rolls_back_and_cleans_staging(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self._skill(root, valid=False)
            workspace = root / "workspace"
            installer = SkillInstaller(workspace)
            with self.assertRaises(ValueError):
                installer.install(str(source))
            self.assertEqual(list((workspace / ".staging").iterdir()), [])
            self.assertEqual(list((workspace / "skills").iterdir()), [])


if __name__ == "__main__":
    unittest.main()

class ReviewRegressionTests(unittest.TestCase):
    def test_symlink_install_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); src=self._make(root) if False else root/'src'; src.mkdir(); (src/'skill.json').write_text(json.dumps(manifest())); (src/'outside').write_text('x'); (src/'link').symlink_to(src/'outside'); inst=SkillInstaller(root/'ws')
            with self.assertRaises(ValueError): inst.install(str(src))
            self.assertEqual(list((root/'ws/.staging').iterdir()), [])
