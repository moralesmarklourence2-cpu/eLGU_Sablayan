# EVENT OPERATOR GUIDE — eLGU Sablayan Digital Activation Ceremony

## Pre-Event Checklist (30–60 Minutes Before Ceremony)
1. **Disable distractions:** Turn on Windows *Do Not Disturb* / *Focus Assist*, disable screen savers and sleep timers, and close email/chat apps.
2. **Display & Audio Routing:**
   - Connect HDMI/DisplayPort to the venue LED wall / projector (`1920×1080` or `3840×2160` @ 60 Hz recommended; extend or mirror as configured by AV crew).
   - Connect audio line-out to the venue mixer; soundcheck `output/audio/eLGU_Sablayan_Final_Audio.wav` and `output/audio/eLGU_Sablayan_Standby_Ambience.wav` to verify clean levels with zero clipping.
3. **Camera Positioning:**
   - Mount webcam/capture camera facing the activation podium at chest-to-shoulder height with even front lighting (avoid strong backlight behind the Mayor).
   - Verify `camera_index` in `gesture-activation/config.json` (`0` = default webcam; use `1` if a laptop built-in camera is `0`).
4. **Offline Verification:** Disconnect Wi-Fi / Ethernet and confirm the system runs 100% offline.

## Launching the Application
Double-click **`scripts/start_ceremony.bat`** (or run `gesture-activation\.venv\Scripts\python.exe gesture-activation\main.py`).

The application starts in **DISARMED (Safe Standby)** mode so stage crew, VIPs, or audience members cannot accidentally trigger the launch before Mayor Bong is in position.

## Live Ceremony Controls

| Key | Action | When to Use |
| :---: | :--- | :--- |
| **`A`** | **Arm / Disarm** gesture sensor | Press **`A`** ~10 seconds before the MC invites Mayor Bong to raise his hand. The status changes from Standby to Armed. |
| **Open palm** | **Automatic gesture launch** | Once armed, the first open palm above 50% confidence starts the 38-second film. Exactly 50% stays on standby. Either hand can trigger. |
| **`SPACE`** | **Manual Activation Override** | Instant backup trigger. Works even if the camera is unplugged, lighting fails, or MediaPipe is unavailable. |
| **`R` then `Y`** | **Reset to Standby** | Press `R`, then press `Y` within 4 seconds to confirm reset. Prevents accidental mid-ceremony resets. |
| **`F`** | **Toggle Fullscreen** | Switch between fullscreen LED wall presentation and windowed mode. |
| **`ESC`** | **Exit Fullscreen** | Exits fullscreen safely (press `Q` while windowed to quit). |

## Final Frame Hold (Photo Opportunity)
At the end of the 38-second video, the application automatically holds the crisp **`WELCOME TO DIGITAL SABLAYAN — OFFICIALLY LAUNCHED`** final frame indefinitely for applause, documentation, and stage photos until the operator explicitly resets (`R` → `Y`).

## Emergency Fallback Procedure
- If the camera disconnects mid-standby: the viewport cleanly switches to `Camera offline / Manual launch ready`. Simply press **`SPACE`** on Mayor Bong's gesture cue.
- Backup standalone video files are always ready in `output/final/` (`eLGU_Sablayan_Digital_Launch_1080p.mp4` and `eLGU_Sablayan_Digital_Launch_Seal_4K.mp4`) for direct playback in any media player if needed.
- Privacy Note: The application processes camera frames purely in RAM. No camera video or hand landmark data is recorded, saved, or transmitted.
