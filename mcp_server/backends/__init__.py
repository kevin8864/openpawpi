import os
from .mock_backend import MockRobotBackend
from .ros2_backend import ROS2RobotBackend
def create_backend(mode='auto'):
 mode=os.getenv('OPENPAWPI_BACKEND',mode)
 if mode=='mock': return MockRobotBackend()
 if mode=='ros2': return ROS2RobotBackend()
 try: return ROS2RobotBackend()
 except Exception: return MockRobotBackend()
