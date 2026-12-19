"""OpenPawPi First Kid Skill: Wholesome Random Joke of the Day (100% offline, kid-friendly!)."""
from __future__ import annotations

import datetime
import random
from typing import Any, Dict

# Kids can add their own favorite jokes right into these two lists!
JOKES_ZH = [
    "为什么小狗从来不用带伞？因为它一抖身子就能自己甩干呀！汪！",
    "为什么恐龙看不到星星？因为它已经睡着做美梦啦！",
    "为什么小鸭子过马路要排成一排？因为这样谁都不会走丢呀！",
    "机器人最喜欢吃什么零食？薯片——因为是“芯片”呀！",
    "为什么大象不用电脑？因为它怕旁边的“鼠标”！",
    "为什么香蕉去医院看医生？因为它觉得自己有点“皮”太滑啦！",
    "小狗最擅长什么乐器？汪汪鼓，一敲就开心！",
]

JOKES_EN = [
    "why did the chicken cross the road? to get to the other side",
    "Why did the robot dog sit on the clock? Because it wanted to be a watch dog! Woof!",
    "What do you call a sleeping dinosaur? A dino-snore!",
    "Why did the rubber duck cross the living room? To cheer on its robot dog friend!",
    "What is a robot's favorite snack? Computer chips!",
    "Why do elephants never use computers? Because they are afraid of the mouse!",
    "What kind of dog loves magic tricks? A Labracadabrador!",
    "Why did the cookie go to the nurse? Because it felt a little crummy!",
]


def joke_tell_daily(lang: str = "en") -> Dict[str, Any]:
    """Return a cheerful, wholesome random joke in Chinese ('zh') or English ('en')."""
    use_zh = str(lang or "").strip().lower().startswith("zh")
    pool = JOKES_ZH if use_zh else JOKES_EN
    joke = random.choice(pool)
    return {
        "ok": True,
        "date": datetime.date.today().isoformat(),
        "lang": "zh" if use_zh else "en",
        "joke": joke,
    }


TOOLS = [
    {
        "name": "joke_tell_daily",
        "description": "Tell a cheerful, kid-friendly, wholesome random joke of the day in English ('en') or Mandarin Chinese ('zh').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lang": {
                    "type": "string",
                    "enum": ["en", "zh"],
                    "description": "Language of the joke: 'zh' for Chinese, 'en' for English.",
                }
            },
            "additionalProperties": False,
        },
    }
]


def handle(name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    arguments = arguments or {}
    if name == "joke_tell_daily":
        return joke_tell_daily(lang=arguments.get("lang", "en"))
    return {"ok": False, "error": f"Unknown tool: {name}"}
