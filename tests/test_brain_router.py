import os
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from unittest.mock import patch
from brain.router import HybridLLMRouter
from brain.voice_bridge import VoiceBridge
from brain.nanobot_config import generate_nanobot_config

class TestBrain(unittest.TestCase):
    def test_config_paths(self):
        project_root = Path(__file__).resolve().parents[1]
        cfg = generate_nanobot_config(project_root)
        self.assertEqual(Path(cfg["workspace"]).resolve(), (project_root / "workspace").resolve())
        with tempfile.TemporaryDirectory() as d:
            repo_root = Path(d)
            nested = repo_root / "Projects" / "OpenPawPi"
            (nested / "workspace").mkdir(parents=True)
            for p in (repo_root, nested):
                self.assertTrue(generate_nanobot_config(p)["workspace"].endswith("OpenPawPi/workspace"))
    def test_fallback_missing_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False), patch.object(HybridLLMRouter, "_post", return_value={"message": {"content": "ok"}}):
            self.assertEqual(HybridLLMRouter().complete([]).provider, "ollama")
    def test_offline(self):
        with patch.object(HybridLLMRouter, "_post", return_value={"message": {"content": "ok"}}): self.assertEqual(HybridLLMRouter(force_offline=True).complete([]).provider, "ollama")
    def test_voice_tools_and_history(self):
        class R:
            def __init__(self): self.i=0
            def complete(self, messages, tools=None):
                from brain.router import RouterResponse
                self.i += 1
                return RouterResponse(tool_calls=[{"id":"1","function":{"name":"x","arguments":"{}"}}]) if self.i == 1 else RouterResponse(content="done")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/"IDENTITY.md").write_text("PawPi"); (p/"SOUL.md").write_text("warm"); (p/"USER.md").write_text("owner"); (p/"skills/puppypi").mkdir(parents=True); (p/"skills/puppypi/SKILL.md").write_text("tools")
            out=[]; b=VoiceBridge(router=R(), tool_executor=lambda n,a: {"ok":1}, speaker=out.append, workspace=p); b.run_turn("hi"); self.assertEqual(out,["done"]); self.assertTrue(b.system_prompt)
if __name__ == "__main__": unittest.main()
