"""
Activation state machine for the eLGU Sablayan Digital Activation Ceremony.
Handles operator arming, gesture hold continuity with brief-drop tolerance,
one-time activation locking, manual keyboard override, and confirmed reset.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import time


class SystemState(str, Enum):
    DISARMED = "DISARMED"
    ARMED = "ARMED"
    ACTIVATED = "ACTIVATED"
    HOLDING_FINALE = "HOLDING_FINALE"


@dataclass
class ActivationConfig:
    target_gesture: str = "Open_Palm"
    min_confidence: float = 0.50
    hold_duration_sec: float = 0.0
    max_interruption_sec: float = 0.25
    reset_confirm_window_sec: float = 4.0


@dataclass
class GestureSample:
    gesture_name: str | None
    confidence: float
    hand_count: int = 0


class ActivationController:
    """
    Deterministic, side-effect-free state controller for gesture activation.
    Prevents accidental audience triggers via operator arming and one-time lock.
    """

    def __init__(self, config: ActivationConfig | None = None) -> None:
        self.config = config or ActivationConfig()
        self.state: SystemState = SystemState.DISARMED
        self.hold_elapsed_sec: float = 0.0
        self._last_update_ts: float | None = None
        self._last_valid_ts: float | None = None
        self._reset_prompt_ts: float | None = None
        self.trigger_source: str | None = None
        self.locked: bool = False

    @property
    def progress(self) -> float:
        if self.config.hold_duration_sec <= 0:
            return 1.0 if self.locked else 0.0
        return max(0.0, min(1.0, self.hold_elapsed_sec / self.config.hold_duration_sec))

    @property
    def awaiting_reset_confirm(self) -> bool:
        return self._reset_prompt_ts is not None

    def arm(self) -> bool:
        """Arm the system for gesture detection (only from DISARMED)."""
        if self.state == SystemState.DISARMED and not self.locked:
            self.state = SystemState.ARMED
            self.hold_elapsed_sec = 0.0
            self._last_valid_ts = None
            return True
        return False

    def disarm(self) -> bool:
        """Disarm back to safe standby (only when ARMED)."""
        if self.state == SystemState.ARMED:
            self.state = SystemState.DISARMED
            self.hold_elapsed_sec = 0.0
            self._last_valid_ts = None
            return True
        return False

    def toggle_arm(self) -> SystemState:
        if self.state == SystemState.DISARMED:
            self.arm()
        elif self.state == SystemState.ARMED:
            self.disarm()
        return self.state

    def manual_activate(self, now: float | None = None) -> bool:
        """
        Manual Spacebar override. Works in DISARMED or ARMED states, even when
        the camera or MediaPipe is unavailable. Respects one-time lock.
        """
        if self.locked or self.state in (SystemState.ACTIVATED, SystemState.HOLDING_FINALE):
            return False
        self.state = SystemState.ACTIVATED
        self.locked = True
        self.hold_elapsed_sec = self.config.hold_duration_sec
        self.trigger_source = "MANUAL_KEYBOARD"
        self._reset_prompt_ts = None
        return True

    def mark_playback_finished(self) -> None:
        if self.state == SystemState.ACTIVATED:
            self.state = SystemState.HOLDING_FINALE

    def request_reset(self, now: float | None = None) -> None:
        """Operator pressed R — open confirmation window."""
        ts = time.monotonic() if now is None else now
        self._reset_prompt_ts = ts

    def confirm_reset(self, now: float | None = None) -> bool:
        """Operator pressed Y within confirmation window — reset cleanly to DISARMED."""
        ts = time.monotonic() if now is None else now
        if self._reset_prompt_ts is None:
            return False
        if (ts - self._reset_prompt_ts) <= self.config.reset_confirm_window_sec:
            self.state = SystemState.DISARMED
            self.locked = False
            self.hold_elapsed_sec = 0.0
            self._last_valid_ts = None
            self._last_update_ts = None
            self._reset_prompt_ts = None
            self.trigger_source = None
            return True
        self._reset_prompt_ts = None
        return False

    def cancel_reset_prompt_if_expired(self, now: float | None = None) -> None:
        ts = time.monotonic() if now is None else now
        if self._reset_prompt_ts is not None:
            if (ts - self._reset_prompt_ts) > self.config.reset_confirm_window_sec:
                self._reset_prompt_ts = None

    def update(self, sample: GestureSample, now: float | None = None) -> bool:
        """
        Process a gesture frame. Returns True ONLY on the single transition frame
        where gesture hold completes and triggers activation.
        """
        ts = time.monotonic() if now is None else now
        self.cancel_reset_prompt_if_expired(ts)

        dt = 0.0 if self._last_update_ts is None else max(0.0, min(0.25, ts - self._last_update_ts))
        self._last_update_ts = ts

        if self.state != SystemState.ARMED or self.locked:
            return False

        is_valid = (
            sample.gesture_name == self.config.target_gesture
            and sample.confidence > self.config.min_confidence
        )

        if is_valid:
            self.hold_elapsed_sec += dt
            self._last_valid_ts = ts
            if self.hold_elapsed_sec >= self.config.hold_duration_sec:
                self.state = SystemState.ACTIVATED
                self.locked = True
                self.hold_elapsed_sec = self.config.hold_duration_sec
                self.trigger_source = "MEDIAPIPE_OPEN_PALM"
                return True
        else:
            # Tolerate brief tracking drops up to max_interruption_sec
            if self._last_valid_ts is None:
                self.hold_elapsed_sec = 0.0
            else:
                gap = ts - self._last_valid_ts
                if gap > self.config.max_interruption_sec:
                    self.hold_elapsed_sec = 0.0
                    self._last_valid_ts = None

        return False
