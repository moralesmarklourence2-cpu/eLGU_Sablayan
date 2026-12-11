# Sablayan launch assets

| Use | Project files | Source |
| --- | --- | --- |
| Municipality and platform identity | `assets/official-logos/official_sablayan_seal.png`, `official_elgu_logo.png` | Existing municipal seal and eLGU artwork supplied in the launch project. |
| Service title cards, recap and standby | `assets/service-logos/{elcr,bpco,ecedula,enews,egovpay}.png` | Byte-for-byte copies of the five supplied wordmarks in the earlier Sablayan launch project's `public/logos` folder. Its source file named `eLGU.png` reads “eCedula / Community Tax Certificate”. |
| Service panels | `assets/generated-visuals/` | Eight provided images, including four for the eNews montage. |
| Cinematic score | `assets/audio/Avengers quadrilogy title cards The Avengers Age of Ultron Infinity War Endgame.Enhanced HD.mp3` | User-supplied MP3. The edit and cue frames are in `launch-edit.json`. |
| Opening voice | `output/audio/eLGU_Sablayan_AI_Voice.wav` | Existing processed synthetic voice cue. |
| Standby and effects | `output/audio/stems/` | Locally synthesized ambience, sweeps, chimes and impacts. |
| Fonts | `assets/fonts/` | Bundled Montserrat and JetBrains Mono. |
| Gesture recognition | `gesture-activation/models/gesture_recognizer.task` | Bundled MediaPipe gesture recognizer. |

## Software Dependencies & Licenses
- **HyperFrames** (`0.10.26`) — Open-source HTML-to-MP4 rendering engine
- **Three.js** — MIT License
- **GSAP** — Standard GSAP License (bundled locally)
- **MediaPipe** (`1.3.0`) — Apache 2.0 License
- **OpenCV** (`opencv-python`) — Apache 2.0 License
- **FFmpeg / FFprobe** (`ffmpeg-static`, `ffprobe-static`) — GPL/LGPL static binaries
