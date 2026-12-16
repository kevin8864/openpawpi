"""Debounced low-voltage protection independent of UI and game loops."""
from __future__ import annotations

import time
from typing import Callable, Optional


class BatteryGuard:
    def __init__(self, read_voltage_fn: Callable[[], float], warn_fn: Callable[[float], object], shutdown_fn: Callable[[], object], lie_down_fn: Optional[Callable[[], object]] = None, is_stock_remote_fn: Optional[Callable[[], bool]] = None, warn_v: float = 7.0, critical_v: float = 6.7, debounce_s: float = 3.0, clock_fn: Callable[[], float] = time.monotonic):
        self.read_voltage_fn = read_voltage_fn
        self.warn_fn = warn_fn
        self.shutdown_fn = shutdown_fn
        self.lie_down_fn = lie_down_fn
        self.is_stock_remote_fn = is_stock_remote_fn or (lambda: False)
        self.warn_v = warn_v
        self.critical_v = critical_v
        self.debounce_s = debounce_s
        self.clock_fn = clock_fn
        self._warn_since: Optional[float] = None
        self._critical_since: Optional[float] = None
        self._last_warn_at = -float("inf")
        self._shutdown = False

    def check(self, now: Optional[float] = None) -> float:
        voltage = float(self.read_voltage_fn())
        t = self.clock_fn() if now is None else now
        if voltage < self.warn_v:
            if self._warn_since is None:
                self._warn_since = t
            if t - self._warn_since >= self.debounce_s and t - self._last_warn_at >= self.debounce_s:
                self.warn_fn(voltage)
                self._last_warn_at = t
        else:
            self._warn_since = None

        if voltage < self.critical_v:
            if self._critical_since is None:
                self._critical_since = t
            if t - self._critical_since >= self.debounce_s and not self._shutdown:
                self._shutdown = True
                if not self.is_stock_remote_fn() and self.lie_down_fn is not None:
                    try:
                        self.lie_down_fn()
                    except Exception:
                        pass
                try:
                    self.shutdown_fn()
                except Exception:
                    pass
        else:
            self._critical_since = None
        return voltage

    tick = check
    update = check

