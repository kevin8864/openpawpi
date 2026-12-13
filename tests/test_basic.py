"""
基础测试
"""
import sys
import os

# 添加项目根目录到 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestPlatform:
    """平台测试"""

    def test_import_platform(self):
        """测试导入平台模块"""
        from src.platform import get_platform
        assert get_platform is not None

    def test_get_platform(self):
        """测试获取平台"""
        from src.platform import get_platform
        platform = get_platform()
        assert platform.name is not None
        assert hasattr(platform, 'is_embedded')


class TestBrain:
    """Brain 测试"""

    def test_import_brain(self):
        """测试导入 Brain"""
        from src.core.brain import BrainEngine
        assert BrainEngine is not None

    def test_brain_init(self):
        """测试 Brain 初始化"""
        from src.core.brain import BrainEngine
        brain = BrainEngine()
        assert brain.model == "glm-edge-4b"
        assert brain.ollama_url == "http://localhost:11434"


class TestMemory:
    """记忆测试"""

    def test_import_memory(self):
        """测试导入 Memory"""
        from src.core.memory import MemorySystem, Memory, MemoryType
        assert MemorySystem is not None
        assert Memory is not None
        assert MemoryType is not None

    def test_memory_create(self):
        """测试创建记忆"""
        import tempfile
        from src.core.memory import MemorySystem, MemoryType

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            memory = MemorySystem(db_path=db_path)

            m = memory.remember(
                content="测试记忆",
                memory_type=MemoryType.FACT,
                importance=5
            )
            assert m.content == "测试记忆"


class TestPersonality:
    """性格测试"""

    def test_import_personality(self):
        """测试导入 Personality"""
        from src.core.personality import PersonalityEngine
        assert PersonalityEngine is not None

    def test_detect_emotion(self):
        """测试情感检测"""
        from src.core.personality import PersonalityEngine
        personality = PersonalityEngine()

        emotion = personality.detect_emotion("我好开心！")
        assert emotion == "happy"

        emotion = personality.detect_emotion("这是什么？")
        assert emotion == "curious"
