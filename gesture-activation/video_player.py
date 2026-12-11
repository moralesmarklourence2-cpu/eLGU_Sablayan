"""
Offline local audio & video playback manager for the live ceremony.
Preloads audio buffers and opens the prerendered MP4 before activation so
the 38-second launch starts immediately with zero noticeable delay.
"""

from __future__ import annotations

from pathlib import Path
import threading
import time

import cv2
import numpy as np
import sounddevice as sd
import soundfile as sf


class StandbyAudioLoop:
    """Continuously loops the calm Midnight Civic Tech standby ambience with smooth fade-out."""

    def __init__(self, wav_path: Path) -> None:
        self.wav_path = wav_path
        self.data: np.ndarray | None = None
        self.sr: int = 48000
        self._pos: int = 0
        self._gain: float = 0.0
        self._target_gain: float = 0.0
        self._stream: sd.OutputStream | None = None
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        if not self.wav_path.exists():
            return
        try:
            data, sr = sf.read(str(self.wav_path), dtype="float32", always_2d=True)
            self.data = data
            self.sr = int(sr)
        except Exception as exc:
            print(f"[audio] Failed to preload standby ambience: {exc}")

    def start(self, volume: float = 0.8) -> None:
        if self.data is None:
            return
        with self._lock:
            self._target_gain = volume
            self._gain = volume
            if self._stream is not None:
                return
            try:
                self._stream = sd.OutputStream(
                    samplerate=self.sr,
                    channels=self.data.shape[1],
                    dtype="float32",
                    callback=self._callback,
                    blocksize=1024,
                )
                self._stream.start()
            except Exception as exc:
                print(f"[audio] Standby output unavailable: {exc}")
                self._stream = None

    def _callback(self, outdata: np.ndarray, frames: int, time_info, status) -> None:
        if self.data is None:
            outdata.fill(0)
            return
        n = len(self.data)
        chunk = np.empty((frames, self.data.shape[1]), dtype=np.float32)
        rem = frames
        dst = 0
        while rem > 0:
            take = min(rem, n - self._pos)
            chunk[dst : dst + take] = self.data[self._pos : self._pos + take]
            self._pos = (self._pos + take) % n
            dst += take
            rem -= take

        # Smooth gain ramp
        if abs(self._gain - self._target_gain) > 1e-4:
            ramp = np.linspace(self._gain, self._target_gain, frames, dtype=np.float32)
            self._gain = float(ramp[-1])
            outdata[:] = chunk * ramp[:, None]
        else:
            outdata[:] = chunk * self._gain

    def fade_out_and_stop(self, fade_sec: float = 0.35) -> None:
        with self._lock:
            self._target_gain = 0.0
        time.sleep(min(0.4, max(0.05, fade_sec)))
        self.stop()

    def stop(self) -> None:
        with self._lock:
            if self._stream is not None:
                try:
                    self._stream.stop()
                    self._stream.close()
                except Exception:
                    pass
                self._stream = None


class LaunchVideoPlayer:
    """
    Synchronized offline MP4 + WAV player with preloaded audio buffer
    and persistent final-frame hold.
    """

    def __init__(
        self,
        video_path: Path,
        audio_path: Path,
        final_frame_path: Path | None = None,
    ) -> None:
        self.video_path = video_path
        self.audio_path = audio_path
        self.final_frame_path = final_frame_path

        self.cap: cv2.VideoCapture | None = None
        self.fps: float = 30.0
        self.total_frames: int = 1140
        self.duration_sec: float = 38.0

        self.audio_data: np.ndarray | None = None
        self.audio_sr: int = 48000
        self.final_frame_img: np.ndarray | None = None

        self._start_ts: float | None = None
        self._last_frame_idx: int = -1
        self._last_frame_bgr: np.ndarray | None = None
        self.finished: bool = False

        self.preload()

    def preload(self) -> None:
        if self.video_path.exists():
            self.cap = cv2.VideoCapture(str(self.video_path))
            if self.cap.isOpened():
                fps = self.cap.get(cv2.CAP_PROP_FPS)
                if fps and fps > 1.0:
                    self.fps = float(fps)
                cnt = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if cnt > 0:
                    self.total_frames = cnt
                    self.duration_sec = cnt / self.fps
                # Pre-buffer first frame
                ret, frm = self.cap.read()
                if ret:
                    self._last_frame_bgr = frm
                    self._last_frame_idx = 0
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        if self.audio_path.exists():
            try:
                data, sr = sf.read(str(self.audio_path), dtype="float32", always_2d=True)
                self.audio_data = data
                self.audio_sr = int(sr)
            except Exception as exc:
                print(f"[player] Failed to preload master audio: {exc}")

        if self.final_frame_path and self.final_frame_path.exists():
            img = cv2.imread(str(self.final_frame_path))
            if img is not None:
                self.final_frame_img = img

    def start(self) -> None:
        self.finished = False
        self._last_frame_idx = -1
        if self.cap is not None and self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        if self.audio_data is not None:
            try:
                sd.stop()
                sd.play(self.audio_data, self.audio_sr, blocking=False)
            except Exception as exc:
                print(f"[player] Audio playback warning: {exc}")
        self._start_ts = time.perf_counter()

    def get_frame(self, target_w: int, target_h: int) -> tuple[np.ndarray, bool]:
        """Return the time-synced frame (resized to display) and whether playback finished."""
        if self._start_ts is None:
            self.start()

        elapsed = time.perf_counter() - (self._start_ts or time.perf_counter())
        if elapsed >= self.duration_sec or self.finished:
            self.finished = True
            hold = self.final_frame_img if self.final_frame_img is not None else self._last_frame_bgr
            if hold is None:
                hold = np.zeros((target_h, target_w, 3), dtype=np.uint8)
            return self._fit(hold, target_w, target_h), True

        target_idx = min(self.total_frames - 1, int(elapsed * self.fps))
        if self.cap is not None and self.cap.isOpened():
            if target_idx > self._last_frame_idx:
                # Advance sequentially for small deltas; seek only if far behind
                if target_idx - self._last_frame_idx > 4:
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
                    ret, frm = self.cap.read()
                    if ret:
                        self._last_frame_bgr = frm
                        self._last_frame_idx = target_idx
                else:
                    while self._last_frame_idx < target_idx:
                        ret, frm = self.cap.read()
                        if not ret:
                            self.finished = True
                            break
                        self._last_frame_bgr = frm
                        self._last_frame_idx += 1

        frame = self._last_frame_bgr
        if frame is None:
            frame = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        return self._fit(frame, target_w, target_h), self.finished

    def stop_and_reset(self) -> None:
        try:
            sd.stop()
        except Exception:
            pass
        self._start_ts = None
        self.finished = False
        self._last_frame_idx = -1
        if self.cap is not None and self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def close(self) -> None:
        self.stop_and_reset()
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    @staticmethod
    def _fit(img: np.ndarray, w: int, h: int) -> np.ndarray:
        if img.shape[1] == w and img.shape[0] == h:
            return img
        return cv2.resize(img, (w, h), interpolation=cv2.INTER_LINEAR)
