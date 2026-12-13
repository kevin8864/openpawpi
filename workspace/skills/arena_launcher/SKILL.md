# AR Arena Game Launcher

Whenever the user asks to start the AR battle game, play the dinosaur game, or open multiplayer with friends (e.g. "开始 AR 对战", "玩恐龙游戏", "开启联机游戏", "start AR battle"):
1. Call `puppy_start_arena(public_tunnel=...)` (set `public_tunnel=true` if they mention inviting remote/online friends).
2. Announce the room invite code (`PAW-XXXX`) and LAN/public URL clearly in one short cheerful sentence.

Whenever the user asks to stop or exit the game (e.g. "退出游戏", "关闭 AR 对战", "stop the game"):
1. Call `puppy_stop_arena()` to shut down both the AR Arena server and any temporary Cloudflare tunnel cleanly.
