import os
from .mock_backend import MockRobotBackend
from .ros2_backend import ROS2RobotBackend
from .rosbridge_backend import RosbridgeRobotBackend


def create_backend(mode='auto'):
 mode=os.getenv('OPENPAWPI_BACKEND',mode)
 if mode=='mock': return MockRobotBackend()
 if mode=='ros2': return ROS2RobotBackend()
 if mode=='rosbridge': return RosbridgeRobotBackend()
 for cls in (ROS2RobotBackend, RosbridgeRobotBackend):
  try: return cls()
  except Exception: pass
 return MockRobotBackend()
