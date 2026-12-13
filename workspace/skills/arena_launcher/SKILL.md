# AR Arena Game Launcher

Whenever the user asks to start the AR battle game, play the dinosaur game, or open multiplayer with friends (e.g. "开始 AR 对战", "玩恐龙游戏", "开启联机游戏", "start AR battle"):
1. Call `puppy_start_arena(public_tunnel=...)` (set `public_tunnel=true` if they mention inviting remote/online friends).
2. Announce the room invite code (`PAW-XXXX`) and LAN/public URL clearly in one short cheerful sentence.

Whenever the user asks to stop or exit the game (e.g. "退出游戏", "关闭 AR 对战", "stop the game"):
1. Call `puppy_stop_arena()` to shut down both the AR Arena server and any temporary Cloudflare tunnel cleanly.

Whenever the user asks to change which real-world toys or objects are enemies vs. allies (e.g. "今天遥控车和乐高小人是敌人", "把泰迪熊设为友军", "把小鸭子改成敌人", "make the water bottle an enemy"):
1. Translate the object names into concise English open-vocabulary labels (e.g. `"toy car"`, `"lego minifigure"`, `"teddy bear"`, `"rubber duck"`, `"water bottle"`).
2. Call `puppy_set_arena_toys(add_enemies=..., add_allies=..., remove=...)` (or `enemy_classes` / `ally_classes` if replacing the whole list).
3. Confirm the updated enemy/ally lineup briefly in the user's language.
