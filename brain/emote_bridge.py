"""Translate textual emotes into robot actions and speech-safe text."""
import re

_MAPPINGS = [
    (("歪头", "歪着头", "好奇", "竖起耳朵", "tilt head", "tilts head", "tilting head", "curious"), ("puppy_express_emotion", {"emotion": "curious"})),
    (("摇尾巴", "开心", "高兴", "笑", "眨眨眼", "happy", "wag", "wags", "wagging", "smile", "smiles", "smiling", "😊", "😄"), ("puppy_express_emotion", {"emotion": "happy"})),
    (("兴奋", "激动", "期待", "汪", "excited", "excitedly", "bark", "barks", "barking", "woof", "🎉"), ("puppy_express_emotion", {"emotion": "excited"})),
    (("点头", "nod", "nods", "nodding"), ("puppy_run_action", {"action_name": "nod"})),
    (("握手", "伸出爪子", "shake hand", "shakes hand", "paw"), ("puppy_run_action", {"action_name": "shake_hands"})),
    (("鞠躬", "行礼", "bow", "bows", "bowing"), ("puppy_run_action", {"action_name": "bow"})),
    (("挥手", "招手", "wave", "waves", "waving", "👋"), ("puppy_run_action", {"action_name": "wave"})),
    (("坐下", "sit", "sits", "sitting"), ("puppy_run_action", {"action_name": "sit"})),
    (("趴下", "躺下", "lie down", "lies down"), ("puppy_run_action", {"action_name": "lie_down"})),
    (("太空步", "跳舞", "moonwalk", "dance", "dances", "dancing"), ("puppy_run_action", {"action_name": "moonwalk"})),
    (("困", "打哈欠", "sleepy", "yawn", "yawns", "yawning", "😴"), ("puppy_express_emotion", {"emotion": "sleepy"})),
    (("打招呼", "greeting"), ("puppy_express_emotion", {"emotion": "greeting"})),
]
_KEYWORDS = (
    "歪着头", "竖起耳朵", "眨眨眼", "摇着尾巴", "伸出爪子", "竖起手指", "双手比划",
    "期待地", "开心地", "笑眯眯", "小声", "大声", "汪汪", "叫一声",
    "tilts", "wags", "wagging", "barks", "nods", "waves", "smiles", "whispers", "excitedly",
)
_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")

def _cue_match(cue, text):
    cue = cue.lower()
    if re.fullmatch(r"[a-z ]+", cue):
        return bool(re.search(r"(?<![A-Za-z])" + re.escape(cue) + r"(?![A-Za-z])", text, re.I))
    return cue in text.lower()

def _is_direction(s):
    if re.fullmatch(r"\s*[0-9]+(?:\s*[+\-*/]\s*[0-9]+)+\s*", s):
        return False
    return any(any(_cue_match(cue, s) for cue in cues) for cues, _ in _MAPPINGS) or any(
        (_cue_match(k, s) if re.fullmatch(r"[A-Za-z ]+", k) else k in s) for k in _KEYWORDS
    )

def _actions(text, max_actions):
    if max_actions <= 0:
        return []
    found = []
    for cues, action in _MAPPINGS:
        if any(_cue_match(cue, text) for cue in cues) and action not in found:
            found.append(action)
            if len(found) >= max_actions:
                break
    return found

def parse_emotes_and_clean(text: str, max_actions: int = 2):
    spans = []
    for m in re.finditer(r"\(([^()]*)\)|（([^（）]*)）|\*([^*\n]+)\*", text):
        spans.append(m.group(1) or m.group(2) or m.group(3))
    actions = _actions(" ".join(spans) + " " + " ".join(_EMOJI_RE.findall(text)), max(0, max_actions))
    def paren(m):
        content = m.group(1) or m.group(2)
        return "" if _is_direction(content) else m.group(0)
    cleaned = re.sub(r"\(([^()]*)\)|（([^（）]*)）", paren, text)
    cleaned = re.sub(r"\*([^*\n]+)\*", lambda m: "" if _is_direction(m.group(1)) else m.group(0), cleaned)
    cleaned = _EMOJI_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, actions

def clean_for_tts(text: str) -> str:
    cleaned, _ = parse_emotes_and_clean(text)
    # Remove markdown markers while retaining a standalone multiplication star.
    cleaned = re.sub(r"(?<!\s)[*_`~#]+|[*_`~#]+(?!\s)", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned
