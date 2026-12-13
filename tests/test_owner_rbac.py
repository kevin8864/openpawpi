"""Unit tests for universal Owner RBAC and exclusive pet rename lock."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from brain.owner_rbac import OwnerRBAC
from mcp_server.backends import MockRobotBackend
from mcp_server.server import Server


class TestOwnerRBAC(unittest.TestCase):
    def _setup_workspace(self, td: str) -> Path:
        ws = Path(td) / "workspace"
        ws.mkdir(parents=True)
        (ws / "IDENTITY.md").write_text("# Identity\n- **Name**: PawPi\n- **Role**: Robot Dog\n", encoding="utf-8")
        (ws / "owners.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "pet_name": "PawPi",
                    "owners": {
                        "KidOwner": {"role": "primary_owner", "permissions": ["rename", "edit_personality", "manage_skills"]},
                        "ParentOwner": {"role": "co_owner", "permissions": ["edit_personality", "manage_skills", "enroll_family", "manage_owners"]},
                    },
                }
            ),
            encoding="utf-8",
        )
        return ws

    def test_exclusive_rename_permission_and_identity_update(self):
        with tempfile.TemporaryDirectory() as td:
            ws = self._setup_workspace(td)
            rbac = OwnerRBAC(ws)

            denied_parent = rbac.set_name("RoboDog", requester="ParentOwner")
            self.assertFalse(denied_parent["ok"])
            self.assertIn("KidOwner", denied_parent["error"])

            denied_guest = rbac.set_name("StrayDog", requester="Stranger")
            self.assertFalse(denied_guest["ok"])

            allowed = rbac.set_name("Sparky", requester="kidowner")  # case-insensitive
            self.assertTrue(allowed["ok"])
            self.assertEqual(allowed["pet_name"], "Sparky")
            self.assertEqual(allowed["renamed_by"], "KidOwner")
            self.assertIn("- **Name**: Sparky", (ws / "IDENTITY.md").read_text(encoding="utf-8"))

            # Reload from disk verifies persistence
            rbac2 = OwnerRBAC(ws)
            self.assertEqual(rbac2.get_identity()["pet_name"], "Sparky")

    def test_multi_owner_permissions_and_invalid_names(self):
        with tempfile.TemporaryDirectory() as td:
            ws = self._setup_workspace(td)
            rbac = OwnerRBAC(ws)
            self.assertTrue(rbac.check_permission("ParentOwner", "enroll_family")["allowed"])
            self.assertFalse(rbac.check_permission("KidOwner", "enroll_family")["allowed"])
            self.assertFalse(rbac.check_permission("ParentOwner", "rename")["allowed"])
            self.assertFalse(rbac.check_permission("ParentOwner", "unknown_perm")["allowed"])
            self.assertFalse(rbac.set_name("", "KidOwner")["ok"])
            self.assertFalse(rbac.set_name("A" * 40, "KidOwner")["ok"])
            self.assertFalse(rbac.set_name("Bad\nName", "KidOwner")["ok"])

    def test_open_mode_when_unconfigured_and_mcp_tools(self):
        with tempfile.TemporaryDirectory() as td:
            server = Server(MockRobotBackend(), workspace_dir=td)
            tools = {t["name"] for t in server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
            self.assertTrue({"puppy_get_identity", "puppy_set_name", "puppy_check_permission"}.issubset(tools))

            # Unconfigured workspace defaults to open mode
            res = server.handle(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "puppy_set_name", "arguments": {"new_name": "Bolt", "requester": "Anyone"}},
                }
            )
            data = json.loads(res["result"]["content"][0]["text"])
            self.assertTrue(data["ok"])
            self.assertEqual(data["pet_name"], "Bolt")


if __name__ == "__main__":
    unittest.main()
