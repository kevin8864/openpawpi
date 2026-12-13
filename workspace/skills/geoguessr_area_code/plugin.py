"""GeoGuessr-style US area code quiz with all 346 active US geographic area codes."""
from __future__ import annotations

import json
import random
from pathlib import Path

_DATA_FILE = Path(__file__).resolve().parent / "area_codes.json"
_records = json.loads(_DATA_FILE.read_text(encoding="utf-8"))
_rng = random.Random()
_current = None
_mode = None
_score = _streak = _best_streak = _total_played = 0

TOOLS = [
    {
        "name": "geo_new_question",
        "description": "Start a US area code question across 346 US area codes (supports easy, medium, hard, or all difficulty).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["code_to_place", "place_to_code"]},
                "difficulty": {"type": "string", "enum": ["easy", "medium", "hard", "all"]},
                "seed": {"type": ["integer", "null"]},
            },
        },
    },
    {"name": "geo_hint", "description": "Get a hint for the current question.", "inputSchema": {"type": "object"}},
    {
        "name": "geo_check_answer",
        "description": "Check a player's answer.",
        "inputSchema": {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]},
    },
    {"name": "geo_score", "description": "Show quiz score and streak.", "inputSchema": {"type": "object"}},
    {"name": "geo_reset", "description": "Reset the quiz session.", "inputSchema": {"type": "object"}},
]


def _norm(value):
    return "".join(ch.lower() for ch in str(value).strip() if ch.isalnum())


def handle(tool_name: str, arguments: dict) -> dict:
    global _current, _mode, _score, _streak, _best_streak, _total_played
    if tool_name == "geo_new_question":
        mode = arguments.get("mode", "code_to_place")
        if mode not in ("code_to_place", "place_to_code"):
            return {"success": False, "error": "mode must be code_to_place or place_to_code"}
        difficulty = arguments.get("difficulty", "easy")
        if difficulty not in ("easy", "medium", "hard", "all"):
            return {"success": False, "error": "difficulty must be easy, medium, hard, or all"}
        pool = _records if difficulty == "all" else [r for r in _records if r["tier"] == difficulty]
        if arguments.get("seed") is not None:
            _rng.seed(arguments["seed"])
        _current = _rng.choice(pool)
        _mode = mode
        result = {
            "success": True,
            "mode": mode,
            "difficulty": difficulty,
            "pool_size": len(pool),
            "code": _current["code"],
            "city": _current["city"],
            "state": _current["state"],
            "state_name": _current["state_name"],
        }
        result["question"] = (
            f"Which US city or state is area code {_current['code']}?"
            if mode == "code_to_place"
            else f"What is {_current['city']}, {_current['state']}'s area code?"
        )
        if mode == "place_to_code":
            result.pop("city")
            result.pop("state")
            result.pop("state_name")
        return result
    if tool_name == "geo_hint":
        return {"success": True, "hint": _current["hint"]} if _current else {"success": False, "error": "No active question. Call geo_new_question first."}
    if tool_name == "geo_check_answer":
        if not _current:
            return {"success": False, "error": "No active question. Call geo_new_question first."}
        record = _current
        raw_answer = str(arguments.get("answer", "")).strip()
        if _mode == "place_to_code":
            correct = raw_answer == record["code"]
        else:
            answer = _norm(raw_answer)
            valid = {
                _norm(record["city"]),
                _norm(record["city"] + ", " + record["state"]),
                _norm(record["city"] + " " + record["state_name"]),
                _norm(record["state"]),
                _norm(record["state_name"]),
            } | {_norm(a) for a in record.get("aliases", [])}
            correct = answer in valid
        _current = None
        _total_played += 1
        if correct:
            _score += 1
            _streak += 1
            _best_streak = max(_best_streak, _streak)
        else:
            _streak = 0
        return {
            "success": True,
            "correct": correct,
            "score": _score,
            "streak": _streak,
            "best_streak": _best_streak,
            "celebrate_action": ("moonwalk" if _streak >= 3 else "wave" if correct else "nod"),
            "answer": {"code": record["code"], "city": record["city"], "state": record["state"], "state_name": record["state_name"]},
        }
    if tool_name == "geo_score":
        return {"success": True, "score": _score, "streak": _streak, "best_streak": _best_streak, "total_played": _total_played, "total_area_codes": len(_records)}
    if tool_name == "geo_reset":
        _score = _streak = _best_streak = _total_played = 0
        _current = None
        _mode = None
        return {"success": True, "score": 0, "streak": 0, "best_streak": 0, "total_played": 0}
    return {"success": False, "error": f"unknown tool: {tool_name}"}
