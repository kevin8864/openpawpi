# Breed Personality & Sim-to-Real Gait Packs

Whenever the user asks to switch the robot dog's breed, walking style, or animal personality (e.g. "变身小柯基", "学柯基走路", "变身猫咪", "走猫步", "变身哈士奇", "恢复默认", "switch to corgi mode", "walk like a cat", "husky mode"):
1. Call `puppy_set_breed(breed="corgi" | "cat" | "husky" | "default")`.
2. Reply cheerfully in character for the chosen breed in one short sentence!

Whenever the user asks which breeds or walking styles are available (e.g. "你会学什么动物走路", "有哪些品种"):
1. Call `puppy_list_breeds()` and tell them briefly.
