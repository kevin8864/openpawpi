import os
import unittest
from unittest.mock import patch

from brain.router import HybridLLMRouter


class TestProviderPresets(unittest.TestCase):
    def test_deepseek_preset(self):
        with patch.dict(os.environ, {"OPENPAWPI_LLM_PROVIDER": "deepseek", "DEEPSEEK_API_KEY": "sk-ds"}, clear=False):
            r = HybridLLMRouter()
            self.assertEqual(r.cloud_provider, "deepseek")
            self.assertEqual(r.gemini_key, "sk-ds")
            self.assertEqual(r.gemini_model, "deepseek-chat")
            self.assertIn("api.deepseek.com", r.gemini_url)
            self.assertFalse(r.supports_direct_audio)

    def test_qwen_preset(self):
        with patch.dict(os.environ, {"OPENPAWPI_LLM_PROVIDER": "qwen", "DASHSCOPE_API_KEY": "sk-qw"}, clear=False):
            r = HybridLLMRouter()
            self.assertEqual(r.cloud_provider, "qwen")
            self.assertEqual(r.gemini_model, "qwen-turbo")
            self.assertIn("dashscope.aliyuncs.com", r.gemini_url)

    def test_ollama_provider_forces_offline(self):
        with patch.dict(os.environ, {"OPENPAWPI_LLM_PROVIDER": "ollama"}, clear=False):
            r = HybridLLMRouter()
            self.assertTrue(r.force_offline)


if __name__ == "__main__":
    unittest.main()
