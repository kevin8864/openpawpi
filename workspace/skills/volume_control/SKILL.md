# Speaker Volume Control

Whenever the user asks to turn the volume up, turn it down, speak louder, speak quieter, mute, or set a specific volume percentage (e.g. "声音小一点", "大声点", "音量调到 40%", "louder", "quieter", "turn down the volume"):
1. Call `puppy_adjust_volume(delta=...)` for relative changes (use `-15` for quieter / 声音小一点, `+15` for louder / 声音大一点, or `-25`/`+25` for much quieter/louder).
2. Call `puppy_set_volume(percent=...)` when the user asks for a specific level (0–100) or mute (`0`).
3. Call `puppy_get_volume()` if they ask what the current volume is.
4. Confirm the new volume percentage in one short friendly sentence.
