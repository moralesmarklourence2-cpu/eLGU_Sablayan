"""
eLGU Sablayan — Interactive Live Standby & MediaPipe Gesture Activation App
===========================================================================
Controls:
  A     : Arm / Disarm gesture activation (prevents accidental audience triggers)
  SPACE : Manual activation override (works even if camera/MediaPipe fails)
  R     : Request reset to standby (press Y within 4s to confirm)
  F     : Toggle fullscreen
  ESC   : Exit fullscreen (press Q when windowed to quit cleanly)
"""

from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from activation_controller import ActivationConfig, ActivationController, GestureSample, SystemState
from gesture_detector import (
    COL_GOLD,
    COL_NAVY,
    COL_WHITE,
    DetectionResult,
    HandGestureDetector,
    draw_holographic_hand_overlay,
)
from video_player import LaunchVideoPlayer, StandbyAudioLoop

APP_DIR = Path(__file__).resolve().parent
WINDOW_NAME = "eLGU Sablayan — Digital Activation System"


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def resolve_video_path(cfg: dict) -> Path:
    p4k = (APP_DIR / cfg.get("video_path_4k", "")).resolve()
    p1080 = (APP_DIR / cfg.get("video_path_1080p", "")).resolve()
    if cfg.get("prefer_4k", False) and p4k.exists():
        return p4k
    if p1080.exists():
        return p1080
    return p4k


ASSETS = APP_DIR.parent / "assets"
VIEWPORT = (552, 154, 1216, 528)
SERVICES = ("elcr", "bpco", "ecedula", "enews", "egovpay")


@lru_cache(maxsize=24)
def font(size: int, weight: str = "Medium"):
    return ImageFont.truetype(str(ASSETS / "fonts" / f"Montserrat-{weight}.ttf"), size)


def paste_mark(image, path, box):
    mark = Image.open(path).convert("RGBA")
    mark.thumbnail((box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)
    x = (box[0] + box[2] - mark.width) // 2
    y = (box[1] + box[3] - mark.height) // 2
    image.paste(mark, (x, y), mark)


@lru_cache(maxsize=16)
def standby_layout(armed, camera_ok, detector_ok, threshold, target, hold):
    # Draw the stage once per state. Only the camera and meter change per frame.
    page = Image.new("RGB", (1280, 720), "#0a1c30")
    d = ImageDraw.Draw(page)
    d.rectangle((0, 0, 1279, 5), fill="#dfb559")
    d.rounded_rectangle((56, 30, 260, 106), radius=38, fill="#f7f9fc")
    paste_mark(page, ASSETS / "official-logos/official_sablayan_seal.png", (67, 36, 131, 100))
    paste_mark(page, ASSETS / "official-logos/official_elgu_logo.png", (139, 45, 247, 90))
    d.text((285, 42), "Municipality of Sablayan", font=font(22, "Bold"), fill="#f4f7fa")
    d.text((286, 73), "Occidental Mindoro", font=font(17), fill="#aac1cd")
    status = "Armed" if armed else "Standby"
    d.ellipse((1090, 59, 1103, 72), fill="#65dacf" if armed else "#dfb559")
    d.text((1115, 52), status, font=font(21, "Bold"), fill="#f5f8fa")
    d.line((56, 125, 1223, 125), fill="#345067")
    d.text((56, 181), "eLGU SERVICE LAUNCH", font=font(17, "Bold"), fill="#88e4d6")
    d.text((52, 216), "Digital", font=font(62, "ExtraBold"), fill="#f9f8f3")
    d.text((52, 286), "Sablayan", font=font(70, "ExtraBold"), fill="#f9f8f3")
    ready = camera_ok and detector_ok
    gesture = target.replace("_", " ").lower()
    if not ready:
        prompt, detail = "Manual launch ready", "Press Space on the launch cue."
    elif armed:
        prompt = "Raise your open palm" if target == "Open_Palm" else f"Show {gesture}"
        detail = f"Launches above {threshold:.0%} confidence."
        if hold > 0:
            detail = f"Hold for {hold:g}s above {threshold:.0%} confidence."
    else:
        prompt, detail = "Ready to arm", "Press A when the presenter is ready."
    d.text((56, 397), prompt, font=font(32, "Bold"), fill="#f0cf80")
    d.text((56, 447), detail, font=font(20), fill="#cedce6")
    x, y, right, bottom = VIEWPORT
    d.rectangle((x-2, y-2, right+1, bottom+1), fill="#446477")
    d.rectangle(VIEWPORT, fill="#10283e")
    if not camera_ok:
        d.text(((x+right)//2, 332), "Camera offline", anchor="mm", font=font(33, "Bold"), fill="#d5e2e9")
    label = "Camera offline" if not camera_ok else ("Camera live" if detector_ok else "Gesture sensor unavailable")
    if camera_ok:
        d.text((x, 542), label, font=font(16, "Bold"), fill="#add2d7")
    d.text((56, 575), "Launch services", font=font(15, "Bold"), fill="#c5d7e1")
    d.rounded_rectangle((56, 603, 1224, 663), radius=7, fill="#f7f9fc")
    for idx, service in enumerate(SERVICES):
        left = 56 + idx * 234
        paste_mark(page, ASSETS / f"service-logos/{service}.png", (left+34, 614, left+198, 653))
        if idx:
            d.line((left, 619, left, 647), fill="#c2cfd6")
    d.text((56, 681), "A   Arm / disarm       Space   Launch       R + Y   Reset       F   Fullscreen       Esc   Leave fullscreen", font=font(15), fill="#bfccd6")
    return cv2.cvtColor(np.asarray(page), cv2.COLOR_RGB2BGR)


def render_standby_ui(width, height, cam_frame, camera_ok, detection, controller, t_now):
    cfg = controller.config
    armed = controller.state == SystemState.ARMED
    camera_ok = camera_ok and cam_frame is not None
    canvas = standby_layout(armed, camera_ok, detection.backend_error is None,
                            cfg.min_confidence, cfg.target_gesture, cfg.hold_duration_sec).copy()
    x, y, right, bottom = VIEWPORT
    if camera_ok:
        # Letterbox camera feeds so palm geometry and the landmarks stay aligned.
        h, w = cam_frame.shape[:2]
        scale = min((right-x) / w, (bottom-y) / h)
        view = cv2.resize(cam_frame, (max(1, round(w*scale)), max(1, round(h*scale))))
        palm = detection.sample.gesture_name == cfg.target_gesture
        score = detection.sample.confidence if palm else 0.0
        draw_holographic_hand_overlay(view, detection, score, armed, t_now)
        vh, vw = view.shape[:2]
        left, top = (x+right-vw)//2, (y+bottom-vh)//2
        canvas[top:top+vh, left:left+vw] = view
        if not detection.backend_error:
            label = f"{cfg.target_gesture.replace('_', ' ')}   {score:.1%}"
            cv2.putText(canvas, label, (right-240, 558), cv2.FONT_HERSHEY_SIMPLEX,
                        .60, COL_WHITE, 1, cv2.LINE_AA)
    if controller.awaiting_reset_confirm:
        cv2.rectangle(canvas, (545, 309), (1221, 378), COL_NAVY, -1)
        cv2.putText(canvas, "Press Y to reset to standby", (630, 355),
                    cv2.FONT_HERSHEY_DUPLEX, 1, COL_GOLD, 2, cv2.LINE_AA)
    return cv2.resize(canvas, (width, height), interpolation=cv2.INTER_LINEAR)


def main() -> None:
    parser = argparse.ArgumentParser(description="eLGU Sablayan Digital Activation Ceremony")
    parser.add_argument("--config", type=str, default=str(APP_DIR / "config.json"))
    parser.add_argument("--no-camera", action="store_true", help="Force camera-disconnected fallback test mode")
    parser.add_argument("--windowed", action="store_true", help="Start in windowed mode instead of fullscreen")
    args = parser.parse_args()

    cfg = load_config(Path(args.config))
    fullscreen = bool(cfg.get("fullscreen", True)) and not args.windowed

    controller = ActivationController(
        ActivationConfig(
            target_gesture=cfg.get("gesture", "Open_Palm"),
            min_confidence=float(cfg.get("min_gesture_confidence", 0.50)),
            hold_duration_sec=float(cfg.get("hold_duration_sec", 0.0)),
            max_interruption_sec=float(cfg.get("max_interruption_sec", 0.25)),
            reset_confirm_window_sec=float(cfg.get("reset_confirm_window_sec", 4.0)),
        )
    )

    model_path = (APP_DIR / cfg.get("model_path", "models/gesture_recognizer.task")).resolve()
    detector = HandGestureDetector(
        model_path=model_path,
        max_hands=int(cfg.get("max_hands", 2)),
        min_confidence=controller.config.min_confidence,
        target_gesture=controller.config.target_gesture,
    )

    standby_audio = StandbyAudioLoop((APP_DIR / cfg["standby_audio_path"]).resolve())
    video_path = resolve_video_path(cfg)
    player = LaunchVideoPlayer(
        video_path=video_path,
        audio_path=(APP_DIR / cfg["launch_audio_path"]).resolve(),
        final_frame_path=(APP_DIR / cfg["final_frame_path"]).resolve(),
    )

    # Open camera gracefully (never fail startup if camera is disconnected)
    cap: cv2.VideoCapture | None = None
    camera_ok = False
    if not args.no_camera:
        cap = cv2.VideoCapture(int(cfg.get("camera_index", 0)), cv2.CAP_DSHOW)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(cfg.get("camera_width", 1280)))
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(cfg.get("camera_height", 720)))
            camera_ok = True
        else:
            cap.release()
            cap = None

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    disp_w, disp_h = 1920, 1080
    if fullscreen:
        cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    else:
        cv2.resizeWindow(WINDOW_NAME, 1280, 720)

    standby_audio.start(volume=0.75)

    def trigger_launch() -> None:
        standby_audio.fade_out_and_stop(float(cfg.get("standby_fade_out_sec", 0.35)))
        player.start()

    try:
        while True:
            t_now = time.monotonic()

            if controller.state in (SystemState.DISARMED, SystemState.ARMED):
                cam_frame = None
                if cap is not None:
                    ret, frm = cap.read()
                    if ret:
                        cam_frame = cv2.flip(frm, 1)  # Mirror for intuitive stage interaction
                        camera_ok = True
                    else:
                        camera_ok = False

                if camera_ok and cam_frame is not None:
                    detection = detector.process(cam_frame)
                else:
                    detection = DetectionResult(sample=GestureSample(None, 0.0, 0))

                triggered = controller.update(detection.sample, now=t_now)
                if triggered:
                    trigger_launch()
                    continue

                frame = render_standby_ui(
                    disp_w, disp_h, cam_frame, camera_ok, detection, controller, t_now
                )
                cv2.imshow(WINDOW_NAME, frame)

            else:
                # ACTIVATED or HOLDING_FINALE
                controller.cancel_reset_prompt_if_expired(t_now)
                frame, finished = player.get_frame(disp_w, disp_h)
                if finished:
                    controller.mark_playback_finished()

                if controller.awaiting_reset_confirm:
                    frame = frame.copy()
                    msg = "CONFIRM RESET TO STANDBY? PRESS [Y] TO CONFIRM"
                    (cw, _), _ = cv2.getTextSize(msg, cv2.FONT_HERSHEY_DUPLEX, 0.85, 2)
                    bx = (disp_w - cw) // 2 - 24
                    by = disp_h - 120
                    cv2.rectangle(frame, (bx, by), (bx + cw + 48, by + 64), COL_NAVY, -1)
                    cv2.rectangle(frame, (bx, by), (bx + cw + 48, by + 64), COL_GOLD, 2)
                    cv2.putText(
                        frame, msg, (bx + 24, by + 42),
                        cv2.FONT_HERSHEY_DUPLEX, 0.85, COL_GOLD, 2, cv2.LINE_AA
                    )

                cv2.imshow(WINDOW_NAME, frame)

            key = cv2.waitKey(15) & 0xFF
            if key == 255:
                continue
            elif key in (ord("a"), ord("A")):
                controller.toggle_arm()
            elif key == ord(" "):
                if controller.manual_activate(now=t_now):
                    trigger_launch()
            elif key in (ord("r"), ord("R")):
                controller.request_reset(now=t_now)
            elif key in (ord("y"), ord("Y")):
                if controller.confirm_reset(now=t_now):
                    player.stop_and_reset()
                    standby_audio.start(volume=0.75)
            elif key in (ord("f"), ord("F")):
                fullscreen = not fullscreen
                mode = cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL
                cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, mode)
            elif key == 27:  # ESC exits fullscreen
                if fullscreen:
                    fullscreen = False
                    cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL)
                else:
                    break
            elif key in (ord("q"), ord("Q")) and not fullscreen:
                break

            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        standby_audio.stop()
        player.close()
        detector.close()
        if cap is not None:
            cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
