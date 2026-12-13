"""
模拟语音引擎 - Mac 开发用
"""
import sys


class MockVoiceEngine:
    """模拟语音引擎，用于 Mac 本地开发"""

    def __init__(self):
        self.is_listening = False
        self.wake_word_detected = False

    def listen(self, timeout: float = 5.0) -> str:
        """模拟听取用户输入"""
        try:
            user_input = input("🎤 [模拟输入] ")
            return user_input.strip()
        except EOFError:
            return ""

    def speak(self, text: str, emotion: str = "neutral"):
        """模拟语音输出"""
        emotion_emoji = {
            "happy": "😊",
            "curious": "🤔",
            "excited": "🎉",
            "calm": "😌",
            "sleepy": "😴",
            "neutral": "🔊"
        }
        emoji = emotion_emoji.get(emotion, "🔊")
        print(f"{emoji} 帕皮: {text}")

    def wait_for_wake_word(self, wake_word: str = "帕皮"):
        """等待唤醒词"""
        print(f"💤 等待唤醒词 '{wake_word}'（按回车模拟）...")
        try:
            input()
            print(f"✅ 检测到唤醒词: {wake_word}")
            self.wake_word_detected = True
        except EOFError:
            pass

    def is_active(self) -> bool:
        """检查是否在活跃对话中"""
        # 简单实现：返回 True 让对话继续
        return True

    def stop_listening(self):
        """停止监听"""
        self.is_listening = False
