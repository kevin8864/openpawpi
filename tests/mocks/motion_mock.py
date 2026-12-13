"""
模拟动作控制器 - Mac 开发用
"""


class MockMotionController:
    """模拟动作控制器，用于 Mac 本地开发"""

    EMOTION_ACTIONS = {
        "happy": "摇尾巴 🐕",
        "curious": "歪头看 🤔",
        "excited": "跳起来 🎉",
        "calm": "安静坐下 🧘",
        "sleepy": "趴下休息 😴",
        "neutral": "站立 👀"
    }

    TRICKS = {
        "sit": "坐下",
        "stand": "站立",
        "shake": "握手",
        "roll": "翻滚",
        "dance": "跳舞",
        "bow": "鞠躬"
    }

    def __init__(self):
        self.current_action = "stand"

    def do_action(self, action: str):
        """执行指定动作"""
        print(f"🤖 [模拟动作] 执行: {action}")
        self.current_action = action

    def express_emotion(self, emotion: str):
        """用动作表达情感"""
        action = self.EMOTION_ACTIONS.get(emotion, self.EMOTION_ACTIONS["neutral"])
        print(f"🤖 [模拟动作] {action} (情感: {emotion})")
        self.current_action = emotion

    def do_trick(self, trick_name: str):
        """表演特技"""
        trick = self.TRICKS.get(trick_name, f"未知特技: {trick_name}")
        print(f"🤖 [模拟特技] 🎪 {trick}")

    def wag_tail(self):
        """摇尾巴"""
        self.do_action("wag_tail")
        print("🤖 [模拟动作] 🐕 摇尾巴~")

    def tilt_head(self):
        """歪头"""
        self.do_action("tilt_head")
        print("🤖 [模拟动作] 🐕 歪头看?")

    def jump(self):
        """跳"""
        self.do_action("jump")
        print("🤖 [模拟动作] 🐕 跳!")

    def lie_down(self):
        """趴下"""
        self.do_action("lie_down")
        print("🤖 [模拟动作] 🐕 趴下...")

    def get_status(self) -> dict:
        """获取当前状态"""
        return {
            "current_action": self.current_action,
            "available_tricks": list(self.TRICKS.keys())
        }
