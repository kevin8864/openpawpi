import argparse
from .backends import create_backend
from .server import run
p=argparse.ArgumentParser(); p.add_argument('--backend',choices=['auto','mock','ros2'],default='auto'); p.add_argument('--camera',choices=['auto','mock','opencv'],default=None); a=p.parse_args(); run(create_backend(a.backend), camera_mode=a.camera)
