import tempfile
import unittest
from pathlib import Path

from skills_loader import SkillPluginManager


PLUGIN = '''TOOLS = [{{"name": "greet", "description": "greet", "inputSchema": {{"type": "object"}}}}]\ndef handle(tool_name, arguments):\n    return {{"value": VALUE}}\nVALUE = {value!r}\n'''


class HotReloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "hello").mkdir()
        (self.root / "hello" / "SKILL.md").write_text("hello v1", encoding="utf-8")
        self.write_plugin("one")

    def tearDown(self):
        self.tmp.cleanup()

    def write_plugin(self, value):
        (self.root / "hello" / "plugin.py").write_text(PLUGIN.format(value=value), encoding="utf-8")

    def test_load_call_and_live_reload(self):
        manager = SkillPluginManager(self.root)
        self.assertEqual(manager.call_tool("greet", {}), {"value": "one"})
        self.write_plugin("two")
        manager.reload()
        self.assertEqual(manager.call_tool("greet", {}), {"value": "two"})

    def test_fault_isolation(self):
        broken = self.root / "broken"
        broken.mkdir()
        (broken / "plugin.py").write_text("def nope(:\n", encoding="utf-8")
        manager = SkillPluginManager(self.root)
        self.assertIn("broken", manager.errors)
        self.assertEqual(manager.call_tool("greet", {}), {"value": "one"})

    def test_skill_markdown_hot_reload(self):
        manager = SkillPluginManager(self.root)
        (self.root / "hello" / "SKILL.md").write_text("hello v2", encoding="utf-8")
        manager.reload()
        self.assertIn("hello v2", manager.get_skills_prompt())

    def test_runtime_exception_isolated(self):
        (self.root / "hello" / "plugin.py").write_text(
            'TOOLS = [{"name":"greet","description":"g","inputSchema":{}}]\ndef handle(tool_name, arguments):\n    raise RuntimeError("boom")\n', encoding="utf-8"
        )
        manager = SkillPluginManager(self.root)
        self.assertEqual(manager.call_tool("greet", {}), {"success": False, "error": "boom"})

    def test_reserved_tool_name_rejected(self):
        (self.root / "hello" / "plugin.py").write_text(
            'TOOLS = [{"name":"puppy_bad","description":"bad","inputSchema":{}}]\n'
            'def handle(tool_name, arguments): return {}\n', encoding="utf-8"
        )
        manager = SkillPluginManager(self.root)
        self.assertIn("hello", manager.errors)
        self.assertIn("reserved", manager.errors["hello"])
        self.assertFalse(manager.has_tool("puppy_bad"))

    def test_intra_plugin_duplicate_tool_name_rejected(self):
        (self.root / "hello" / "plugin.py").write_text(
            'TOOLS = [{"name":"same","description":"one","inputSchema":{}}, '
            '{"name":"same","description":"two","inputSchema":{}}]\n'
            'def handle(tool_name, arguments): return {}\n', encoding="utf-8"
        )
        manager = SkillPluginManager(self.root)
        self.assertIn("hello", manager.errors)
        self.assertIn("duplicate", manager.errors["hello"])
        self.assertFalse(manager.has_tool("same"))


if __name__ == "__main__":
    unittest.main()
