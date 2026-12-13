#!/usr/bin/env python3
"""
OpenPawPi 主程序
机器狗帕皮的"大脑"
"""
import sys
import os
import signal
import logging
from datetime import datetime
from pathlib import Path

# 添加项目根目录到 path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.platform import get_platform, is_raspberry_pi
from src.core import BrainEngine, MemorySystem, PersonalityEngine


class OpenPawPi:
    """OpenPawPi 机器狗主类"""

    def __init__(self):
        # 获取平台适配器
        self.platform = get_platform()
        print(f"🖥️  平台: {self.platform.name}")
        print(f"📦 嵌入式: {self.platform.is_embedded}")

        # 初始化组件
        self.voice = self.platform.get_voice_engine()
        self.motion = self.platform.get_motion_controller()
        self.brain = BrainEngine()
        self.memory = MemorySystem(db_path=str(PROJECT_ROOT / "data" / "memory.db"))
        self.personality = PersonalityEngine()

        # 当前对话的人
        self.current_person = None

        # 运行状态
        self.running = False

        # 设置日志
        self._setup_logging()

    def _setup_logging(self):
        """设置日志"""
        log_dir = PROJECT_ROOT / "logs"
        log_dir.mkdir(exist_ok=True)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_dir / "openpawpi.log"),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def start(self):
        """启动机器狗"""
        self.logger.info("OpenPawPi 启动中...")
        print("\n" + "="*50)
        print("🐕 OpenPawPi - 帕皮")
        print("="*50)

        # 检查 Ollama 连接
        if self.brain.test_connection():
            models = self.brain.get_available_models()
            print(f"🧠 Ollama 已连接，可用模型: {models}")
        else:
            print("⚠️  Ollama 未连接，请先启动 Ollama 服务")
            print("   运行: ollama serve &")
            return

        # 加载记忆
        memories = self.memory.get_all_memories(limit=5)
        if memories:
            print(f"💭 记忆加载完成，共 {len(memories)} 条")

        print("="*50)
        print("💤 等待唤醒... 说 '帕皮' 来唤醒我")
        print("="*50 + "\n")

        self.running = True

        # 主循环
        try:
            while self.running:
                self._wait_and_interact()
        except KeyboardInterrupt:
            self.logger.info("收到中断信号")
        finally:
            self.shutdown()

    def _wait_and_interact(self):
        """等待唤醒并交互"""
        # 等待唤醒词
        self.voice.wait_for_wake_word("帕皮")

        # 打招呼
        greeting = self.personality.get_greeting(self.current_person)
        self.voice.speak(greeting, emotion="happy")
        if self.motion:
            self.motion.express_emotion("happy")

        # 对话循环
        self._conversation_loop()

    def _conversation_loop(self):
        """对话循环"""
        while self.running:
            # 听用户说
            user_input = self.voice.listen()
            if not user_input:
                continue

            # 检查退出命令
            if self._is_exit_command(user_input):
                farewell = self.personality.get_farewell()
                self.voice.speak(farewell, emotion="calm")
                self.brain.clear_history()
                break

            # 获取相关记忆
            memories = self.memory.recall(user_input)
            memory_texts = [m.content for m in memories]

            # 思考
            context = {"person": self.current_person}
            response = self.brain.think(
                user_input,
                context=context,
                memories=memory_texts
            )

            # 检测情感并表达
            emotion, action = self.personality.detect_emotion_and_action(response)
            if self.motion:
                self.motion.do_action(action)

            # 说话
            self.voice.speak(response, emotion=emotion)

            # 尝试提取并记住重要信息
            self._maybe_remember(user_input, response)

    def _is_exit_command(self, text: str) -> bool:
        """检查是否是退出命令"""
        exit_keywords = ["拜拜", "再见", "走了", "不聊了", "退出", "结束"]
        return any(kw in text for kw in exit_keywords)

    def _maybe_remember(self, user_input: str, response: str):
        """尝试提取并记住重要信息"""
        # 简单规则：检测特定模式
        import re

        # 检测 "我叫xxx" 模式
        name_match = re.search(r"我[叫是]([^，。！？\s]+)", user_input)
        if name_match:
            name = name_match.group(1)
            self.memory.remember(
                content=f"用户的名字是{name}",
                memory_type=self.memory.MemoryType.FACT if hasattr(self.memory, 'MemoryType') else "fact",
                person=name,
                importance=8
            )
            self.current_person = name
            self.logger.info(f"记住用户名字: {name}")

    def shutdown(self):
        """关闭"""
        self.logger.info("OpenPawPi 关闭中...")
        self.running = False

        # 保存记忆到文件（备份）
        try:
            backup_path = PROJECT_ROOT / "data" / "memory_backup.json"
            self.memory.export_memories(str(backup_path))
            self.logger.info(f"记忆已备份到 {backup_path}")
        except Exception as e:
            self.logger.error(f"备份记忆失败: {e}")

        print("\n🐕 帕皮去睡觉了，汪汪~")


def main():
    """入口函数"""
    # 设置信号处理
    def signal_handler(sig, frame):
        print("\n收到退出信号...")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 启动
    pawpi = OpenPawPi()
    pawpi.start()


if __name__ == "__main__":
    main()
