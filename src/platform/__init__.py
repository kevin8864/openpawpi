"""
OpenPawPi 平台适配层
自动检测运行平台并返回对应的适配器
"""
import platform
import sys


def get_platform():
    """检测当前平台并返回对应的平台适配器"""
    system = platform.system()
    machine = platform.machine().lower()

    if system == "Darwin":
        from .macos import MacOSPlatform
        return MacOSPlatform()
    elif system == "Linux" and ("arm" in machine or "aarch" in machine):
        from .rpi import RPiPlatform
        return RPiPlatform()
    else:
        raise RuntimeError(f"Unsupported platform: {system} {machine}")


def is_raspberry_pi() -> bool:
    """检查是否运行在树莓派上"""
    try:
        with open("/proc/cpuinfo", "r") as f:
            return "Raspberry Pi" in f.read()
    except:
        return False
