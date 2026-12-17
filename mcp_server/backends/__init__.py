import os
import sys
import time
from .mock_backend import MockRobotBackend
from .ros2_backend import ROS2RobotBackend
from .rosbridge_backend import RosbridgeRobotBackend


def create_backend(mode='auto'):
    mode = os.getenv('OPENPAWPI_BACKEND', mode)
    if mode == 'mock':
        return MockRobotBackend()
    if mode == 'ros2':
        return ROS2RobotBackend()
    if mode == 'rosbridge':
        return RosbridgeRobotBackend()
    # On Raspberry Pi (Linux), Docker's rosbridge (:9090) can take 10-25s after cold boot.
    # Retry briefly before falling back to MockRobotBackend so cold boots never get stuck in mock!
    wait_s = float(os.getenv('OPENPAWPI_ROSBRIDGE_WAIT_S', '30' if sys.platform.startswith('linux') else '0'))
    deadline = time.monotonic() + max(0.0, wait_s)
    while True:
        for cls in (ROS2RobotBackend, RosbridgeRobotBackend):
            try:
                return cls()
            except Exception:
                pass
        if time.monotonic() >= deadline:
            break
        time.sleep(1.0)
    return MockRobotBackend()
