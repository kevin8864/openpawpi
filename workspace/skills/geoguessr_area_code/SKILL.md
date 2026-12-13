# GeoGuessr US Area Code Challenge

Start a round with `geo_new_question`, using `mode: "code_to_place"` (for example, “Which US city is area code 312?”) or `mode: "place_to_code"` (for example, “What is Chicago's area code?”). Use `geo_hint` when the player asks for a hint; it gives a state or landmark clue.

Send the player's guess to `geo_check_answer` and speak the result. When it returns `celebrate_action`, pair the praise with `puppy_run_action`: use `wave` for a correct answer and `moonwalk` for a streak of three or more. An incorrect answer returns `nod` and reveals the answer. Call `geo_score` to report the current score, streak, and best streak.
