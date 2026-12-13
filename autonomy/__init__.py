"""Autonomy event handling and reflexive safety primitives."""

from .safety import SafetyGuard
from .event_loop import EventType, ProactiveEventLoop

__all__ = ["SafetyGuard", "EventType", "ProactiveEventLoop"]
