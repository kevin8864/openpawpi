"""
平台抽象基类
定义所有平台必须实现的接口
"""
from abc import ABC, abstractmethod


class BasePlatform(ABC):
    """平台抽象基类"""

    @abstractmethod
    def get_voice_engine(self):
        """获取语音引擎"""
        pass

    @abstractmethod
    def get_motion_controller(self):
        """获取动作控制器"""
        pass

    @abstractmethod
    def get_camera(self):
        """获取摄像头（可选）"""
        pass

    @property
    @abstractmethod
    def is_embedded(self) -> bool:
        """是否是嵌入式设备"""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """平台名称"""
        pass
