"""
树莓派平台适配器
连接真实的 PuppyPi 硬件
"""
from .base import BasePlatform


class RPiPlatform(BasePlatform):
    """树莓派/PuppyPi 环境适配器"""

    def __init__(self):
        self._voice = None
        self._motion = None
        self._camera = None

    @property
    def name(self) -> str:
        return "RaspberryPi/PuppyPi"

    @property
    def is_embedded(self) -> bool:
        return True

    def get_voice_engine(self):
        """获取 PuppyPi 语音引擎"""
        if self._voice is None:
            try:
                # 尝试导入 PuppyPi SDK
                from puppi_sdk import Voice
                self._voice = Voice()
            except ImportError:
                # 降级到基础实现
                print("Warning: puppi_sdk not found, using basic voice")
                from voice_basic import BasicVoiceEngine
                self._voice = BasicVoiceEngine()
        return self._voice

    def get_motion_controller(self):
        """获取 PuppyPi 动作控制器"""
        if self._motion is None:
            try:
                from puppi_sdk import Motion
                self._motion = Motion()
            except ImportError:
                print("Warning: puppi_sdk not found, motion disabled")
                self._motion = None
        return self._motion

    def get_camera(self):
        """获取摄像头"""
        if self._camera is None:
            try:
                import cv2
                self._camera = cv2.VideoCapture(0)
            except ImportError:
                print("Warning: OpenCV not found, camera disabled")
                self._camera = None
        return self._camera
