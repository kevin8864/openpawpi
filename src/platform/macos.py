"""
MacOS 平台适配器
用于 Mac 本地开发和测试
"""
from .base import BasePlatform


class MacOSPlatform(BasePlatform):
    """MacOS 开发环境适配器"""

    @property
    def name(self) -> str:
        return "macOS"

    @property
    def is_embedded(self) -> bool:
        return False

    def get_voice_engine(self):
        """Mac 上使用模拟语音引擎"""
        # 延迟导入避免循环依赖
        import sys
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tests', 'mocks'))
        from voice_mock import MockVoiceEngine
        return MockVoiceEngine()

    def get_motion_controller(self):
        """Mac 上使用模拟动作控制器"""
        import sys
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tests', 'mocks'))
        from motion_mock import MockMotionController
        return MockMotionController()

    def get_camera(self):
        """Mac 上可以使用内置摄像头"""
        # 可选：使用 OpenCV 访问 Mac 摄像头
        return None
