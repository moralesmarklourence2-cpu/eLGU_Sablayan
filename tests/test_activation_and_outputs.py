"""
Automated QA test suite for the eLGU Sablayan Digital Activation Ceremony.
Validates:
  1. ActivationController state machine (arming, false-trigger prevention,
     hold continuity, brief tracking interruption tolerance, one-time lock,
     manual override when camera disconnected, confirmed reset).
  2. HandGestureDetector offline model initialization & graceful error handling.
  3. Audio deliverables (existence, 48 kHz stereo, 38.0s master duration).
  4. Rendered 1080p & 4K MP4 deliverables via FFprobe (when rendered).
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gesture-activation"))

from activation_controller import ActivationConfig, ActivationController, GestureSample, SystemState
from gesture_detector import HandGestureDetector

FFPROBE = ROOT / "motion-graphics" / "node_modules" / "ffprobe-static" / "bin" / "win32" / "x64" / "ffprobe.exe"


def test_ceremony_threshold_and_one_frame_launch():
    cfg = json.loads((ROOT / "gesture-activation/config.json").read_text())
    ctrl = ActivationController(ActivationConfig(
        min_confidence=cfg["min_gesture_confidence"], hold_duration_sec=cfg["hold_duration_sec"]
    ))
    palm = GestureSample("Open_Palm", .5001, 1)
    assert not ctrl.update(palm)
    assert ctrl.arm()
    for name, score in [("Open_Palm", .49), ("Open_Palm", .50), ("Closed_Fist", .99), (None, 0)]:
        assert not ctrl.update(GestureSample(name, score, 1))
    assert ctrl.update(palm)
    assert not ctrl.update(palm)


def test_qualifying_second_hand_wins():
    from types import SimpleNamespace
    detector = HandGestureDetector.__new__(HandGestureDetector)
    detector.target_gesture = "Open_Palm"
    detector.min_confidence = .50
    detector._last_frame_ms = -1
    detector._mp = SimpleNamespace(Image=lambda **kwargs: None, ImageFormat=SimpleNamespace(SRGB=1))
    result = SimpleNamespace(
        hand_landmarks=[[SimpleNamespace(x=x, y=.5)] * 21 for x in [.2, .8]],
        gestures=[[SimpleNamespace(category_name=name, score=score)]
                  for name, score in [("Closed_Fist", .99), ("Open_Palm", .51)]],
    )
    detector.recognizer = SimpleNamespace(recognize_for_video=lambda image, timestamp: result)
    detection = detector.process(np.zeros((10, 10, 3), dtype=np.uint8))
    assert detection.sample == GestureSample("Open_Palm", .51, 2)
    assert detection.palm_center_norm == pytest.approx((.8, .5))


def test_disarmed_ignores_open_palm_to_prevent_accidental_triggers():
    ctrl = ActivationController(ActivationConfig(hold_duration_sec=1.2, min_confidence=0.80))
    assert ctrl.state == SystemState.DISARMED
    t = 0.0
    for _ in range(60):
        t += 0.05
        assert ctrl.update(GestureSample("Open_Palm", 0.98, 1), now=t) is False
    assert ctrl.state == SystemState.DISARMED
    assert ctrl.progress == 0.0


def test_armed_requires_confidence_and_full_hold_duration():
    ctrl = ActivationController(ActivationConfig(hold_duration_sec=1.2, min_confidence=0.80))
    ctrl.arm()
    assert ctrl.state == SystemState.ARMED

    # Below confidence threshold must never trigger
    t = 0.0
    for _ in range(40):
        t += 0.05
        assert ctrl.update(GestureSample("Open_Palm", 0.72, 1), now=t) is False
    assert ctrl.state == SystemState.ARMED
    assert ctrl.progress == 0.0

    # Wrong gesture must never trigger
    for _ in range(40):
        t += 0.05
        assert ctrl.update(GestureSample("Closed_Fist", 0.99, 1), now=t) is False
    assert ctrl.state == SystemState.ARMED

    # Valid Open_Palm >= 0.80 held for 1.2s triggers exactly once
    triggered_count = 0
    for _ in range(30):
        t += 0.05
        if ctrl.update(GestureSample("Open_Palm", 0.92, 1), now=t):
            triggered_count += 1
    assert triggered_count == 1
    assert ctrl.state == SystemState.ACTIVATED
    assert ctrl.locked is True
    assert ctrl.trigger_source == "MEDIAPIPE_OPEN_PALM"


def test_brief_tracking_interruption_tolerated_without_false_reset():
    ctrl = ActivationController(
        ActivationConfig(hold_duration_sec=1.2, min_confidence=0.80, max_interruption_sec=0.25)
    )
    ctrl.arm()
    t = 10.0
    # Hold 0.7s
    for _ in range(15):
        t += 0.05
        ctrl.update(GestureSample("Open_Palm", 0.91, 1), now=t)
    assert 0.5 < ctrl.progress < 0.75

    # 0.15s brief occlusion (< 0.25s tolerance) preserves progress
    for _ in range(3):
        t += 0.05
        ctrl.update(GestureSample(None, 0.0, 0), now=t)
    assert ctrl.progress > 0.5

    # Complete remaining hold
    triggered = False
    for _ in range(15):
        t += 0.05
        if ctrl.update(GestureSample("Open_Palm", 0.90, 1), now=t):
            triggered = True
    assert triggered is True
    assert ctrl.state == SystemState.ACTIVATED


def test_long_interruption_resets_progress():
    ctrl = ActivationController(
        ActivationConfig(hold_duration_sec=1.2, min_confidence=0.80, max_interruption_sec=0.25)
    )
    ctrl.arm()
    t = 0.0
    for _ in range(12):
        t += 0.05
        ctrl.update(GestureSample("Open_Palm", 0.92, 1), now=t)
    assert ctrl.progress > 0.4

    # 0.40s gap (> 0.25s) resets hold progress cleanly
    for _ in range(8):
        t += 0.05
        ctrl.update(GestureSample(None, 0.0, 0), now=t)
    assert ctrl.progress == 0.0
    assert ctrl.state == SystemState.ARMED


def test_manual_override_works_without_camera_and_locks_one_time():
    ctrl = ActivationController()
    assert ctrl.state == SystemState.DISARMED
    assert ctrl.manual_activate(now=1.0) is True
    assert ctrl.state == SystemState.ACTIVATED
    assert ctrl.locked is True
    assert ctrl.trigger_source == "MANUAL_KEYBOARD"
    # Second manual trigger is ignored while locked
    assert ctrl.manual_activate(now=2.0) is False


def test_confirmed_reset_and_final_frame_hold():
    ctrl = ActivationController(ActivationConfig(reset_confirm_window_sec=4.0))
    ctrl.manual_activate(now=1.0)
    ctrl.mark_playback_finished()
    assert ctrl.state == SystemState.HOLDING_FINALE

    # Confirm without prior request fails
    assert ctrl.confirm_reset(now=2.0) is False
    # Request reset and let window expire -> fails
    ctrl.request_reset(now=3.0)
    assert ctrl.confirm_reset(now=8.0) is False
    assert ctrl.state == SystemState.HOLDING_FINALE

    # Request reset and confirm within window -> cleanly resets to DISARMED
    ctrl.request_reset(now=10.0)
    assert ctrl.confirm_reset(now=11.5) is True
    assert ctrl.state == SystemState.DISARMED
    assert ctrl.locked is False


def test_mediapipe_offline_model_loads_and_processes_blank_frame():
    model_path = ROOT / "gesture-activation" / "models" / "gesture_recognizer.task"
    assert model_path.exists(), "Offline MediaPipe gesture_recognizer.task model must exist"
    det = HandGestureDetector(model_path=model_path, max_hands=2)
    assert det.error is None
    blank = np.zeros((480, 640, 3), dtype=np.uint8)
    res = det.process(blank)
    assert res.backend_error is None
    assert res.sample.hand_count == 0
    det.close()


def test_audio_deliverables_exist_and_match_specs():
    audio_dir = ROOT / "output" / "audio"
    master = audio_dir / "eLGU_Sablayan_Final_Audio.wav"
    voice = audio_dir / "eLGU_Sablayan_AI_Voice.wav"
    standby = audio_dir / "eLGU_Sablayan_Standby_Ambience.wav"
    for p in (master, voice, standby):
        assert p.exists() and p.stat().st_size > 10_000, f"Missing audio deliverable: {p}"

    probe = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(master)],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    astream = info["streams"][0]
    assert int(astream["sample_rate"]) == 48000
    assert int(astream["channels"]) == 2
    assert abs(float(info["format"]["duration"]) - 38.0) < 0.05


def test_rendered_1080p_and_4k_videos_and_final_frame():
    final_dir = ROOT / "output" / "final"
    v1080 = final_dir / "eLGU_Sablayan_Digital_Launch_1080p.mp4"
    v4k = final_dir / "eLGU_Sablayan_Digital_Launch_Seal_4K.mp4"
    still4k = final_dir / "eLGU_Sablayan_Final_Frame_4K.png"

    assert still4k.exists() and still4k.stat().st_size > 100_000

    for path, exp_w, exp_h in [(v1080, 1920, 1080), (v4k, 3840, 2160)]:
        assert path.exists() and path.stat().st_size > 1_000_000
        probe = subprocess.run(
            [str(FFPROBE), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(probe.stdout)
        vstream = next(s for s in info["streams"] if s["codec_type"] == "video")
        astream = next(s for s in info["streams"] if s["codec_type"] == "audio")
        assert vstream["codec_name"] == "h264"
        assert int(vstream["width"]) == exp_w
        assert int(vstream["height"]) == exp_h
        assert vstream["r_frame_rate"] == "30/1"
        assert int(vstream["nb_frames"]) == 1140
        assert astream["codec_name"] == "aac"
        assert int(astream["sample_rate"]) == 48000
        assert int(astream["channels"]) == 2
        assert abs(float(info["format"]["duration"]) - 38.0) < 0.1



def test_video_soundtracks_match_ceremony_audio():
    ffmpeg = ROOT / "motion-graphics/node_modules/ffmpeg-static/ffmpeg.exe"
    def excerpt(path, start):
        raw = subprocess.check_output([
            str(ffmpeg), "-v", "error", "-ss", str(start), "-i", str(path),
            "-t", "1", "-vn", "-ar", "12000", "-ac", "1", "-f", "f32le", "-",
        ])
        return np.frombuffer(raw, dtype="<f4")

    edit = json.loads((ROOT / "assets/audio/launch-edit.json").read_text())
    source = ROOT / "assets/audio" / edit["music_file"]
    master = ROOT / "output/audio/eLGU_Sablayan_Final_Audio.wav"
    for frame in edit["accent_frames"][1:6]:
        sample_time = frame / edit["fps"] + 1
        mix = excerpt(master, sample_time)
        score = excerpt(source, sample_time + edit["source_in_sec"])
        assert np.corrcoef(mix, score)[0, 1] > .90
    mix = excerpt(master, 14)
    cfg = json.loads((ROOT / "gesture-activation/config.json").read_text())
    for key in ["video_path_1080p", "video_path_4k"]:
        video = ROOT / "gesture-activation" / cfg[key]
        assert np.corrcoef(mix, excerpt(video, 14))[0, 1] > .95
