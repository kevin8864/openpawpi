import tempfile
import unittest
from pathlib import Path

from brain.fast_path import match_fast_action
from brain.fast_tts import cache_key_path, speak_cached_wav, speak_fast_local


class TestFastPathAndTTS(unittest.TestCase):
    def test_fast_path_matches_zh_and_en_actions(self):
        self.assertEqual(match_fast_action("站起来").tool, "puppy_run_action")
        self.assertEqual(match_fast_action("帕皮，坐下！").arguments["action_name"], "sit")
        self.assertEqual(match_fast_action("Hey Puppy walk forward").arguments["direction"], "forward")
        self.assertEqual(match_fast_action("停下").arguments["direction"], "stop")
        self.assertEqual(match_fast_action("大声点").tool, "puppy_set_volume")
        self.assertEqual(match_fast_action("开始AR对战").tool, "puppy_start_arena")

    def test_fast_path_ignores_questions_and_long_chat(self):
        self.assertIsNone(match_fast_action("你会坐下吗？"))
        self.assertIsNone(match_fast_action("为什么恐龙灭绝了"))
        self.assertIsNone(match_fast_action("今天天气怎么样，能给我讲个关于机器狗的长故事吗"))

    def test_cached_wav_playback_hit(self):
        with tempfile.TemporaryDirectory() as td:
            cdir = Path(td)
            phrase = "汪！我在呢，请说！"
            wav = cache_key_path(phrase, cdir)
            wav.write_bytes(b"RIFF" + b"\x00" * 2048)
            called = []
            def fake_runner(cmd, **kw):
                called.append(cmd)
                class R: returncode = 0
                return R()
            self.assertTrue(speak_cached_wav(phrase, "darwin", cache_dir=cdir, runner=fake_runner))
            self.assertTrue(called and str(wav) in called[0])
            self.assertTrue(speak_fast_local(phrase, "darwin", cache_dir=cdir, runner=fake_runner))


if __name__ == "__main__":
    unittest.main()
