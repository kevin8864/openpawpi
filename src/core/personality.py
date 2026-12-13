"""
性格系统 - 情感检测与表达
"""
from typing import Tuple


class PersonalityEngine:
    """性格引擎"""

    # 情感关键词映射
    EMOTION_KEYWORDS = {
        "happy": ["开心", "高兴", "喜欢", "好棒", "太好了", "谢谢", "爱你", "汪"],
        "curious": ["什么", "为什么", "怎么", "如何", "？", "?", "呢"],
        "excited": ["!", "太棒", "太好了", "来玩", "游戏", "出去玩"],
        "calm": ["好的", "嗯", "知道", "明白", "了解"],
        "sleepy": ["累了", "困", "休息", "睡觉", "晚安"],
        "sad": ["难过", "伤心", "不开心", "不想"],
    }

    # 情感对应动作
    EMOTION_ACTIONS = {
        "happy": "wag_tail",
        "curious": "tilt_head",
        "excited": "jump",
        "calm": "sit",
        "sleepy": "lie_down",
        "sad": "droop",
        "neutral": "stand"
    }

    def __init__(self):
        self.default_emotion = "happy"

    def detect_emotion(self, text: str) -> str:
        """从文本检测情感"""
        text_lower = text.lower()

        scores = {}
        for emotion, keywords in self.EMOTION_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                scores[emotion] = score

        if scores:
            # 返回得分最高的情感
            return max(scores, key=scores.get)

        return self.default_emotion

    def get_emotion_action(self, emotion: str) -> str:
        """获取情感对应的动作"""
        return self.EMOTION_ACTIONS.get(emotion, self.EMOTION_ACTIONS["neutral"])

    def detect_emotion_and_action(self, text: str) -> Tuple[str, str]:
        """同时检测情感和对应动作"""
        emotion = self.detect_emotion(text)
        action = self.get_emotion_action(emotion)
        return emotion, action

    def get_greeting(self, person: str = None, time_of_day: str = None) -> str:
        """获取问候语"""
        if person:
            greetings = [
                f"汪~ {person}你来啦！",
                f"{person}！汪汪~",
                f"汪汪~ 是{person}！好开心！",
            ]
        else:
            greetings = [
                "汪~ 你好呀！",
                "汪汪！有人来了~",
                "嗨~ 汪！",
            ]

        # 根据时间调整
        if time_of_day == "morning":
            greetings = [g.replace("汪", "汪~ 早上好") for g in greetings]
        elif time_of_day == "evening":
            greetings = [g.replace("汪", "汪~ 晚上好") for g in greetings]

        import random
        return random.choice(greetings)

    def get_farewell(self) -> str:
        """获取告别语"""
        farewells = [
            "汪汪~ 下次再来玩！",
            "拜拜~ 我会想你的！",
            "汪~ 再见！记得常来找我玩~",
        ]
        import random
        return random.choice(farewells)

    def get_confused_response(self) -> str:
        """获取困惑回复"""
        responses = [
            "汪？我不太明白...",
            "嗯？你再说一遍？",
            "汪... 这个我不太懂",
        ]
        import random
        return random.choice(responses)
