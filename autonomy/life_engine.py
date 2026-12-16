"""OpenPawPi Lifelikeness Engine: 3-state biological rhythm (SLEEPY / ALERT / PLAYFUL), RGB eyes & ultrasonic petting."""
from __future__ import annotations

import os
import random
import threading
import time
from typing import Callable, Optional, Tuple

from autonomy.motion_arbiter import MotionArbiter


# Semantic eye color presets: ultra-soft ~15% indoor brightness
EYE_COLORS = {
    "breathe_blue": (2, 16, 38),
    "blink_cyan": (0, 35, 40),
    "wake_cyan": (0, 35, 40),
    "thinking_amber": (38, 25, 2),
    "happy_green": (6, 35, 16),
    "pet_green": (6, 35, 16),
    "curious_yellow": (38, 32, 4),
    "combat_red": (40, 6, 8),
    "alert_red": (42, 4, 4),
    "fall_red": (42, 4, 4),
    "off": (0, 0, 0),
}


class RGBEyesController:
    """Hiwonder I2C RGB Ultrasonic Eyes driver (addr 0x77) with safe no-op fallback on Mac/mock."""

    I2C_ADDR = 0x77

    def __init__(self, bus_num: int = 1, enable_hw: bool = True):
        self.bus_num = bus_num
        self._enable_hw = enable_hw
        self._i2c_lock = threading.Lock()
        self._bus = None
        self.current_pattern = "breathe_blue"
        self.last_rgb: Tuple[int, int, int] = EYE_COLORS["breathe_blue"]
        if enable_hw:
            try:
                import smbus2  # type: ignore
                self._bus = smbus2.SMBus(bus_num)
            except Exception:
                self._bus = None

    def set_rgb(self, r: int, g: int, b: int, idx: int = 0) -> None:
        """Set RGB color on Hiwonder Sonar eyes (idx 0=both, 1=left, 2=right)."""
        self.last_rgb = (r, g, b)
        with self._i2c_lock:
            if self._bus is None:
                return
            try:
                # Hiwonder Sonar I2C registers: reg 2 = RGB mode (0=solid, 1=breathing), reg 3..5 = LED1, reg 6..8 = LED2
                self._bus.write_byte_data(self.I2C_ADDR, 2, 0)
                if idx in (0, 1):
                    self._bus.write_i2c_block_data(self.I2C_ADDR, 3, [r & 0xFF, g & 0xFF, b & 0xFF])
                if idx in (0, 2):
                    self._bus.write_i2c_block_data(self.I2C_ADDR, 6, [r & 0xFF, g & 0xFF, b & 0xFF])
            except Exception:
                pass

    def set_pattern(self, pattern: str) -> None:
        self.current_pattern = pattern
        r, g, b = EYE_COLORS.get(pattern, EYE_COLORS["breathe_blue"])
        if pattern == "breathe_blue":
            with self._i2c_lock:
                if self._bus is not None:
                    try:
                        # Built-in hardware breathing mode (reg 2 = 1) — zero CPU!
                        self._bus.write_byte_data(self.I2C_ADDR, 2, 1)
                        self._bus.write_i2c_block_data(self.I2C_ADDR, 3, [r, g, b])
                        self._bus.write_i2c_block_data(self.I2C_ADDR, 6, [r, g, b])
                        self.last_rgb = (r, g, b)
                        return
                    except Exception:
                        pass
        self.set_rgb(r, g, b)

    def release_i2c(self) -> None:
        """Close the bus before an exclusive non-companion mode takes it."""
        with self._i2c_lock:
            bus, self._bus = self._bus, None
            if bus is not None:
                try:
                    bus.close()
                except Exception:
                    pass

    def reacquire_i2c(self) -> None:
        """Re-open the bus after returning to companion mode."""
        if not self._enable_hw:
            return
        with self._i2c_lock:
            if self._bus is not None:
                return
            try:
                import smbus2  # type: ignore
                self._bus = smbus2.SMBus(self.bus_num)
            except Exception:
                self._bus = None

    def blink(self, count: int = 1, color_pattern: Optional[str] = None) -> None:
        """Quick lifelike eye blink (off 110ms -> back on)."""
        pat = color_pattern or self.current_pattern
        r, g, b = EYE_COLORS.get(pat, self.last_rgb)
        for _ in range(max(1, count)):
            self.set_rgb(0, 0, 0)
            time.sleep(0.11)
            self.set_rgb(r, g, b)
            if count > 1:
                time.sleep(0.10)
        if pat == "breathe_blue":
            self.set_pattern("breathe_blue")

    def get_distance_cm(self) -> Optional[float]:
        """Read ultrasonic distance in cm (2..400cm). Returns None if sensor unavailable."""
        with self._i2c_lock:
            if self._bus is None:
                return None
            try:
                # Hiwonder Sonar I2C register 0 returns 2 bytes (distance in mm, little-endian)
                data = self._bus.read_i2c_block_data(self.I2C_ADDR, 0, 2)
                dist_mm = (data[1] << 8) | data[0]
                if 20 <= dist_mm <= 4500:
                    return round(dist_mm / 10.0, 1)
            except Exception:
                pass
        return None


class LifeEngine:
    """
    Biological 3-state rhythm for OpenPawPi:
      - SLEEPY  (default & >35s idle): lies flat on belly (zero servo load!), breathing blue eyes, occasional blink.
      - ALERT   (on wake / voice / person): cyan blink, gentle curious head-tilt while chatting, auto-naps on idle.
      - PLAYFUL (gentle hand petting 10..22cm): warm green glow, purr SFX, subtle happy nod.
    """

    def __init__(
        self,
        pose_fn: Optional[Callable[..., object]] = None,
        sfx_fn: Optional[Callable[[str], object]] = None,
        eyes: Optional[RGBEyesController] = None,
        nap_timeout_s: float = 35.0,
        speak_fn: Optional[Callable[[str], object]] = None,
        arbiter: Optional[MotionArbiter] = None,
    ):
        self.pose_fn = pose_fn
        self.sfx_fn = sfx_fn
        self.speak_fn = speak_fn
        self.arbiter = arbiter
        self.eyes = eyes or RGBEyesController(enable_hw=True)
        self._i2c_lock = threading.Lock()
        self.nap_timeout_s = nap_timeout_s
        self.state = "SLEEPY"
        self._lock = threading.Lock()
        self._last_interaction = time.monotonic()
        self._last_blink = time.monotonic()
        self._last_micro_move = time.monotonic()
        self._pet_hold_since: Optional[float] = None
        self._stuck_zone: Optional[str] = None
        self._startup_grace_until = time.monotonic() + 6.0
        self._last_reflex_at = -1e9
        self._busy = False
        self._running = False

    def set_busy(self, busy: bool) -> None:
        """Pause background poses & ultrasonic reflexes while actively executing a command, vision, or game turn."""
        now = time.monotonic()
        with self._lock:
            self._busy = bool(busy)
            self._last_interaction = now
            if not busy:
                # Delay next background micro-motion after an explicit command finishes
                self._last_micro_move = now

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self.enter_sleepy(play_yawn=False)
        threading.Thread(target=self._loop, daemon=True, name="openpawpi-life-engine").start()

    def stop(self) -> None:
        self._running = False

    def _safe_pose(self, **kwargs) -> None:
        if self.pose_fn:
            try:
                self.pose_fn(**kwargs)
            except Exception:
                pass

    def _safe_sfx(self, name: str) -> None:
        if self.sfx_fn:
            try:
                self.sfx_fn(name)
            except Exception:
                pass

    def set_eyes(self, pattern: str) -> None:
        self.eyes.set_pattern(pattern)

    def release_i2c(self) -> None:
        with self._i2c_lock:
            self.eyes.release_i2c()

    def reacquire_i2c(self) -> None:
        with self._i2c_lock:
            self.eyes.reacquire_i2c()

    def _life_pose(self, epoch: Optional[int], **kwargs) -> None:
        if self.arbiter is not None and epoch is not None:
            self.arbiter.run_life_pose(epoch, **kwargs)
        else:
            self._safe_pose(**kwargs)

    def enter_sleepy(self, play_yawn: bool = True) -> None:
        """Lie down softly to unload all 8 servos and enter breathing-blue nap mode."""
        with self._lock:
            self.state = "SLEEPY"
        if play_yawn:
            self._safe_sfx("yawn_sleepy")
        self.eyes.set_pattern("breathe_blue")
        # Official Hiwonder LieDown belly-resting stance (height=-5.0, x_shift=2.0 -> minimal servo torque & heat)
        self._safe_pose(roll=0.0, pitch=0.0, yaw=0.0, height=-5.0, x_shift=2.0, run_time=600)

    def notify_interaction(self, kind: str = "wake") -> None:
        """Transition into ALERT or PLAYFUL when spoken to or petted."""
        now = time.monotonic()
        with self._lock:
            was_sleepy = self.state == "SLEEPY"
            self._last_interaction = now
            self.state = "PLAYFUL" if kind == "pet" else "ALERT"
        if kind == "wake":
            self.eyes.blink(count=2, color_pattern="blink_cyan")
            self._safe_sfx("bark_happy")
            # Pop up & look UP cheerfully toward owner with CG-balanced x_shift=+1.0 (counters top speaker/sonar!)
            self._safe_pose(roll=0.0, pitch=0.18, yaw=0.0, height=-9.8, x_shift=1.0, run_time=380)
            if was_sleepy:
                epoch = self.arbiter.current_epoch if self.arbiter is not None else None
                def _wake_settle():
                    time.sleep(0.42)
                    self._life_pose(epoch, roll=0.0, pitch=0.12, yaw=0.0, height=-9.8, x_shift=1.0, run_time=280)
                threading.Thread(target=_wake_settle, daemon=True).start()
        elif kind == "pet":
            self.eyes.set_pattern("happy_green")
            self._safe_sfx("purr_happy")
            epoch = self.arbiter.current_epoch if self.arbiter is not None else None
            def _pet_wiggle():
                self._life_pose(epoch, roll=0.10, pitch=0.18, yaw=0.0, height=-9.6, x_shift=1.0, run_time=260)
                time.sleep(0.30)
                self._life_pose(epoch, roll=-0.10, pitch=0.14, yaw=0.0, height=-9.6, x_shift=1.0, run_time=260)
                time.sleep(0.30)
                self._life_pose(epoch, roll=0.0, pitch=0.15, yaw=0.0, height=-9.6, x_shift=1.0, run_time=260)
            threading.Thread(target=_pet_wiggle, daemon=True).start()
            if self.speak_fn:
                en_mode = os.getenv("OPENPAWPI_LANG", "zh").strip().lower().startswith("en")
                line = random.choice((
                    "Hehe, that feels so nice!",
                    "Woof! I love head pats!",
                    "Mmm, keep petting me!",
                )) if en_mode else random.choice((
                    "嘿嘿，摸得真舒服！",
                    "汪！最喜欢主人摸头啦！",
                ))
                threading.Thread(target=self.speak_fn, args=(line,), daemon=True).start()
        elif kind == "thinking":
            self.eyes.set_pattern("thinking_amber")
        elif kind == "ready":
            self.eyes.set_pattern("blink_cyan")

    def process_ultrasonic_distance(self, dist_cm: Optional[float], now: Optional[float] = None) -> Optional[str]:
        """Pure-logic ultrasonic petting & startle reflex handler (testable without hardware)."""
        if dist_cm is None:
            self._pet_hold_since = None
            return None
        if dist_cm > 26.0:
            self._stuck_zone = None
            self._pet_hold_since = None
            return None
        t = time.monotonic() if now is None else now
        if now is None and t < self._startup_grace_until:
            # Ignore static desk/wall/bag objects right after boot; require clear air if obstacle sits there
            if dist_cm <= 26.0:
                self._stuck_zone = "close" if dist_cm < 10.0 else "pet"
            return None
        if t - self._last_reflex_at < 5.0:
            return None

        # 1. Sudden close hand (< 10 cm): cute startled lean-back (eyes + short yip SFX only; never spam if wall/tripod is <10cm)
        if dist_cm < 10.0:
            self._pet_hold_since = None
            if self._stuck_zone == "close":
                return None
            self._stuck_zone = "close"
            self._last_reflex_at = t
            self.eyes.set_pattern("curious_yellow")
            self._safe_sfx("startled_yip")
            self._safe_pose(roll=0.0, pitch=0.14, yaw=0.0, height=-8.5, x_shift=0.8, run_time=260)
            return "startled"

        # 2. Gentle hand intentionally hovering close at 10..15.5 cm for 0.6s: affectionate petting response!
        if 10.0 <= dist_cm <= 15.5:
            if self._stuck_zone == "pet":
                return None
            if self._pet_hold_since is None:
                self._pet_hold_since = t
            elif (t - self._pet_hold_since) >= 0.6:
                self._pet_hold_since = None
                self._stuck_zone = "pet"
                self._last_reflex_at = t
                self.notify_interaction("pet")
                return "petted"
        else:
            self._pet_hold_since = None
        return None

    def tick(self, now: Optional[float] = None) -> Optional[str]:
        """Advance biological idle rhythm by one tick. Returns event name if an action fired."""
        t = time.monotonic() if now is None else now
        with self._lock:
            st = self.state
            idle_for = t - self._last_interaction
            busy = self._busy

        # Do NOT compete with active voice turns, face capture, motion commands, or games!
        if busy:
            return None

        # Check ultrasonic sensor for hand-wave / petting interaction
        dist = self.eyes.get_distance_cm()
        reflex = self.process_ultrasonic_distance(dist, now=t)
        if reflex:
            return reflex

        # Auto-nap after idle timeout to protect servos & battery
        if st in ("ALERT", "PLAYFUL") and idle_for >= self.nap_timeout_s:
            self.enter_sleepy(play_yawn=True)
            return "auto_nap"

        # Periodic natural blink (every ~14s while sleepy, ~7s while alert)
        blink_gap = 14.0 if st == "SLEEPY" else 7.0
        if t - self._last_blink >= blink_gap:
            self._last_blink = t
            self.eyes.blink(count=1)
            return "blink"

        # Subtle biological micro-motion (calm 12s cadence when idle in ALERT; CG-balanced x_shift=+1.0!)
        if st == "ALERT" and (t - self._last_micro_move >= 12.0):
            self._last_micro_move = t
            tilt = random.choice((-0.07, 0.07, 0.0))
            pitch = random.choice((0.08, 0.14, 0.05))
            self._safe_pose(roll=tilt, pitch=pitch, yaw=0.0, height=-9.8, x_shift=1.0, run_time=450)
            return "curious_tilt"

        if st == "SLEEPY" and (t - self._last_micro_move >= 18.0):
            self._last_micro_move = t
            # Visible drowsy head glance while resting belly on floor
            self._safe_pose(roll=random.choice((-0.10, 0.10)), pitch=0.14, yaw=0.0, height=-5.8, x_shift=1.5, run_time=500)
            return "drowsy_glance"

        return None

    def _loop(self) -> None:
        while self._running:
            try:
                self.tick()
            except Exception:
                pass
            time.sleep(0.35)
