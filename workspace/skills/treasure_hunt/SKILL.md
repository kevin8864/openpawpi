# Living-Room Embodied Treasure Hunt (Seek -> Mech Turret)

Whenever the user asks the robot dog to find a hidden toy or object in the living room (e.g. "帮我找红色恐龙", "寻找绿色恐龙", "开始客厅寻宝", "find the rubber duck", "seek the dinosaur"):
1. Translate the target object name into a concise English open-vocabulary label (e.g. `"dinosaur"`, `"toy figurine"`, `"rubber duck"`, `"toy car"`).
2. Call `puppy_start_hunt(target=...)` to enter Move-Stabilize-Scan Seek mode (automatically starts AR Arena if needed and switches to Mech Turret mode the instant the target is locked).
3. Announce enthusiastically in one short sentence that the hunt has begun.

Whenever the user asks to stop searching or switch back to Mech Turret mode (e.g. "停止寻宝", "切换炮台模式", "stop hunting"):
1. Call `puppy_stop_hunt()` to brake safely and return to zero-shake Mech Turret stance.
