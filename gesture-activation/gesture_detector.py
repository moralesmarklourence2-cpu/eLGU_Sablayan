"""
MediaPipe Gesture Recognizer wrapper and holographic Midnight Civic Tech
hand-tracking overlay renderer.
Offline-only; no camera frames or landmark data are ever stored or uploaded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import time
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np

from activation_controller import GestureSample

# Midnight Civic Tech BGR colors for OpenCV
COL_NAVY = (48, 27, 8)         # #081B30
COL_DEEP = (20, 10, 3)         # #030A14
COL_TEAL = (156, 155, 19)      # #139B9C
COL_CYAN = (212, 223, 89)      # #59DFD4
COL_GOLD = (55, 175, 212)      # #D4AF37
COL_WHITE = (242, 238, 232)    # #E8EEF2

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


@dataclass
class DetectionResult:
    sample: GestureSample
    landmarks: List[List[Tuple[float, float]]] = field(default_factory=list)
    palm_center_norm: Tuple[float, float] | None = None
    backend_error: str | None = None


class HandGestureDetector:
    """Wraps MediaPipe Tasks GestureRecognizer with graceful degradation."""

    def __init__(
        self,
        model_path: str | Path,
        max_hands: int = 2,
        min_confidence: float = 0.5,
        target_gesture: str = "Open_Palm",
    ) -> None:
        self.model_path = Path(model_path)
        self.max_hands = max_hands
        self.min_confidence = min_confidence
        self.target_gesture = target_gesture
        self.recognizer = None
        self._last_frame_ms = -1
        self.error: str | None = None
        self._init_mediapipe()

    def _init_mediapipe(self) -> None:
        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision as mp_vision

            if not self.model_path.exists():
                self.error = f"Model file missing: {self.model_path}"
                return

            options = mp_vision.GestureRecognizerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(self.model_path)),
                running_mode=mp_vision.RunningMode.VIDEO,
                num_hands=self.max_hands,
                min_hand_detection_confidence=0.5,
                min_hand_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self.recognizer = mp_vision.GestureRecognizer.create_from_options(options)
            self._mp = mp
        except Exception as exc:
            self.error = f"MediaPipe init failed: {exc}"
            self.recognizer = None

    def process(self, bgr_frame: np.ndarray) -> DetectionResult:
        if self.recognizer is None:
            return DetectionResult(
                sample=GestureSample(None, 0.0, 0),
                backend_error=self.error or "MediaPipe unavailable",
            )

        try:
            rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
            mp_img = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
            # Video mode tracks a detected hand between consecutive camera frames.
            frame_ms = max(time.monotonic_ns() // 1_000_000, self._last_frame_ms + 1)
            self._last_frame_ms = frame_ms
            res = self.recognizer.recognize_for_video(mp_img, frame_ms)

            best_name: str | None = None
            best_score: float = 0.0
            best_center: Tuple[float, float] | None = None
            all_landmarks: List[List[Tuple[float, float]]] = []

            hand_lms = res.hand_landmarks or []
            gestures = res.gestures or []

            for idx, lms in enumerate(hand_lms):
                pts = [(lm.x, lm.y) for lm in lms]
                all_landmarks.append(pts)
                if idx < len(gestures) and gestures[idx]:
                    top = gestures[idx][0]
                    # A qualifying palm on either hand takes precedence.
                    valid = top.category_name == self.target_gesture and top.score > self.min_confidence
                    best_valid = best_name == self.target_gesture and best_score > self.min_confidence
                    if (valid, top.score) > (best_valid, best_score):
                        best_score = float(top.score)
                        best_name = str(top.category_name)
                        # Palm centroid (average of wrist + MCP joints 0, 5, 9, 13, 17)
                        palm_ids = [0, 5, 9, 13, 17]
                        cx = sum(pts[i][0] for i in palm_ids) / len(palm_ids)
                        cy = sum(pts[i][1] for i in palm_ids) / len(palm_ids)
                        best_center = (cx, cy)

            return DetectionResult(
                sample=GestureSample(best_name, best_score, len(all_landmarks)),
                landmarks=all_landmarks,
                palm_center_norm=best_center,
            )
        except Exception as exc:
            return DetectionResult(
                sample=GestureSample(None, 0.0, 0),
                backend_error=str(exc),
            )

    def close(self) -> None:
        if self.recognizer is not None:
            try:
                self.recognizer.close()
            except Exception:
                pass
            self.recognizer = None


def draw_holographic_hand_overlay(
    frame: np.ndarray,
    detection: DetectionResult,
    progress: float,
    armed: bool,
    pulse_phase: float = 0.0,
) -> np.ndarray:
    """Draw refined Midnight Civic Tech holographic tracking and scanning ring."""
    h, w = frame.shape[:2]
    overlay = frame.copy()

    # Draw subtle translucent cyan hand skeleton
    for pts in detection.landmarks:
        px = [(int(x * w), int(y * h)) for (x, y) in pts]
        for a, b in HAND_CONNECTIONS:
            cv2.line(overlay, px[a], px[b], COL_CYAN, 2, cv2.LINE_AA)
        for idx, p in enumerate(px):
            rad = 5 if idx in (4, 8, 12, 16, 20) else 3
            col = COL_GOLD if idx in (0, 5, 9, 13, 17) else COL_CYAN
            cv2.circle(overlay, p, rad, col, -1, cv2.LINE_AA)

    # Blend skeleton softly so it looks holographic
    cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

    # Draw circular holographic scanning indicator around palm when hand detected
    if detection.palm_center_norm is not None:
        cx = int(detection.palm_center_norm[0] * w)
        cy = int(detection.palm_center_norm[1] * h)
        base_r = int(min(w, h) * 0.13)
        rot = int((pulse_phase * 90) % 360)

        # Outer dashed/segmented telemetry ring
        cv2.ellipse(frame, (cx, cy), (base_r + 14, base_r + 14), rot, 0, 75, COL_TEAL, 2, cv2.LINE_AA)
        cv2.ellipse(frame, (cx, cy), (base_r + 14, base_r + 14), rot, 120, 195, COL_TEAL, 2, cv2.LINE_AA)
        cv2.ellipse(frame, (cx, cy), (base_r + 14, base_r + 14), rot, 240, 315, COL_TEAL, 2, cv2.LINE_AA)

        # Inner subtle guide ring
        cv2.circle(frame, (cx, cy), base_r, (90, 90, 40), 2, cv2.LINE_AA)

        if armed and progress > 0.0:
            sweep = int(round(360 * progress))
            cv2.ellipse(
                frame,
                (cx, cy),
                (base_r, base_r),
                -90,
                0,
                sweep,
                COL_GOLD if progress > 0.75 else COL_CYAN,
                5,
                cv2.LINE_AA,
            )
            pct_text = f"{int(progress * 100):02d}%"
            cv2.putText(
                frame,
                pct_text,
                (cx - 26, cy + base_r + 36),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                COL_GOLD if progress > 0.75 else COL_CYAN,
                2,
                cv2.LINE_AA,
            )

    return frame
