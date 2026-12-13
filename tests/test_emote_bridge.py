"""Unit tests for emote-to-action bridge and TTS stage-direction cleaning."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from brain.__main__ import _clean_for_tts
from brain.emote_bridge import clean_for_tts, parse_emotes_and_clean
from brain.router import RouterResponse
from brain.voice_bridge import VoiceBridge


class TestEmoteBridge(unittest.TestCase):
    def test_chinese_stage_directions_stripped_and_mapped(self):
        text = "汪~主人好呀！(歪着头期待) 我们来玩游戏吧（眨眨眼）"
        spoken, actions = parse_emotes_and_clean(text)
        self.assertEqual(spoken, "汪~主人好呀！ 我们来玩游戏吧")
        self.assertEqual(
            actions,
            [
                ("puppy_express_emotion", {"emotion": "curious"}),
                ("puppy_express_emotion", {"emotion": "happy"}),
            ],
        )

    def test_english_asterisk_emotes_and_emojis_mapped(self):
        text = "Hello! How about you? *waves* 🐾"
        spoken, actions = parse_emotes_and_clean(text)
        self.assertEqual(spoken, "Hello! How about you?")
        self.assertEqual(actions, [("puppy_run_action", {"action_name": "wave"})])

        spoken2, actions2 = parse_emotes_and_clean("That sounds fun! *wagging tail* 🎉")
        self.assertEqual(spoken2, "That sounds fun!")
        self.assertEqual(
            actions2,
            [
                ("puppy_express_emotion", {"emotion": "happy"}),
                ("puppy_express_emotion", {"emotion": "excited"}),
            ],
        )

    def test_preserves_math_and_normal_parentheticals(self):
        text = "The answer is (2 + 3) * 4 = 20 in Chicago (312) and (visit Chicago) plus (手册) and (头脑风暴)."
        spoken, actions = parse_emotes_and_clean(text)
        self.assertEqual(spoken, text)
        self.assertEqual(actions, [])
        self.assertEqual(clean_for_tts(text), text)

    def test_all_emoji_returns_empty_for_tts(self):
        self.assertEqual(clean_for_tts("🐶🎉"), "")
        self.assertEqual(_clean_for_tts("🐶🎉"), "")

    def test_no_false_positive_actions_on_normal_prose(self):
        text = "Let us visit the rainbow node and use a microwave to spawn food."
        spoken, actions = parse_emotes_and_clean(text)
        self.assertEqual(spoken, text)
        self.assertEqual(actions, [])

    def test_deduplication_and_max_actions_cap(self):
        text = "Hi! *waves* 👋 *nods* *dances* *wags tail*"
        spoken, actions = parse_emotes_and_clean(text, max_actions=2)
        self.assertEqual(spoken, "Hi!")
        self.assertEqual(len(actions), 2)
        self.assertEqual(len({(n, tuple(sorted(a.items()))) for n, a in actions}), 2)

    def test_clean_for_tts_delegation(self):
        raw = "**US Area Code Quiz**! (小声) Ready? 🐶"
        self.assertEqual(_clean_for_tts(raw), "US Area Code Quiz! Ready?")
        self.assertEqual(_clean_for_tts(raw), clean_for_tts(raw))

    def test_voice_bridge_triggers_emote_when_no_explicit_motion_tool(self):
        class FakeRouter:
            def complete(self, messages, tools=None):
                return RouterResponse(content="Great job! *waves* 🐶")

        executed = []
        spoken = []
        bridge = VoiceBridge(
            router=FakeRouter(),
            tool_executor=lambda name, args: executed.append((name, args)) or {"ok": True},
            speaker=spoken.append,
        )
        res = bridge.run_turn("hi")
        self.assertEqual(spoken, ["Great job!"])
        self.assertEqual(res.content, "Great job!")
        self.assertEqual(executed, [("puppy_run_action", {"action_name": "wave"})])

    def test_voice_bridge_skips_emote_when_explicit_motion_tool_called(self):
        class FakeRouter:
            def __init__(self):
                self.calls = 0

            def complete(self, messages, tools=None):
                self.calls += 1
                if self.calls == 1:
                    return RouterResponse(
                        tool_calls=[
                            {
                                "id": "1",
                                "function": {
                                    "name": "puppy_run_action",
                                    "arguments": {"action_name": "moonwalk"},
                                },
                            }
                        ]
                    )
                return RouterResponse(content="Woohoo! *waves* 🎉")

        executed = []
        spoken = []
        bridge = VoiceBridge(
            router=FakeRouter(),
            tool_executor=lambda name, args: executed.append((name, args)) or {"ok": True},
            speaker=spoken.append,
        )
        bridge.run_turn("dance")
        self.assertEqual(spoken, ["Woohoo!"])
        self.assertEqual(executed, [("puppy_run_action", {"action_name": "moonwalk"})])

    def test_voice_bridge_tolerates_tool_executor_failure(self):
        class FakeRouter:
            def complete(self, messages, tools=None):
                return RouterResponse(content="Hello! *waves*")

        def broken_executor(name, args):
            raise RuntimeError("backend offline")

        spoken = []
        bridge = VoiceBridge(
            router=FakeRouter(),
            tool_executor=broken_executor,
            speaker=spoken.append,
        )
        bridge.run_turn("hi")
        self.assertEqual(spoken, ["Hello!"])

    def test_voice_bridge_catches_explicit_tool_executor_failure(self):
        class FakeRouter:
            def __init__(self):
                self.calls = 0

            def complete(self, messages, tools=None):
                self.calls += 1
                if self.calls == 1:
                    return RouterResponse(
                        tool_calls=[
                            {"id": "1", "function": {"name": "puppy_run_action", "arguments": {"action_name": "nod"}}}
                        ]
                    )
                return RouterResponse(content="Sorry, my servo is busy.")

        def broken_executor(name, args):
            raise RuntimeError("servo offline")

        spoken = []
        bridge = VoiceBridge(
            router=FakeRouter(),
            tool_executor=broken_executor,
            speaker=spoken.append,
        )
        bridge.run_turn("nod")
        self.assertEqual(spoken, ["Sorry, my servo is busy."])


if __name__ == "__main__":
    unittest.main()
