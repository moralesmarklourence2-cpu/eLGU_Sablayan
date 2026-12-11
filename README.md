# eLGU Sablayan — Interactive Cinematic Digital Activation Ceremony

**ONE GESTURE. FIVE SERVICES. ONE DIGITAL SABLAYAN.**

A complete, offline-ready, production-grade interactive digital launch system for the **Municipality of Sablayan, Occidental Mindoro, Philippines**, featuring:
1. **38-Second Cinematic Launch Video (4K UHD & 1080p @ 30 FPS)** built with **HyperFrames + Three.js + GSAP** in the **Midnight Civic Tech** visual identity.
2. **Cinematic soundtrack** from the supplied MP3, with the opening voice cue and five service reveals cut to the ceremony cue times.
3. **Fullscreen MediaPipe activation**. Press A to arm. An open palm with confidence strictly above 50% immediately starts the film. Space launches manually. R followed by Y resets the ceremony.

## Service sequence

| Start | End | Scene | On screen |
| ---: | ---: | --- | --- |
| 0.00 s | 5.23 s | Activation acknowledgement | Opening voice cue and illuminated municipal seal |
| 5.23 s | 9.00 s | eLGU services activated | Launch title beside the 3D seal |
| 9.00 s | 12.00 s | eLCR | Civil registration screen |
| 12.00 s | 13.00 s | Seal interlude | Centered seal and lightning |
| 13.00 s | 16.00 s | BPCO | Building permit screens |
| 16.00 s | 17.00 s | Seal interlude | Centered seal and lightning |
| 17.00 s | 19.00 s | eCedula | Community Tax Certificate illustration |
| 19.00 s | 20.00 s | Seal interlude | Centered seal and lightning |
| 20.00 s | 24.00 s | eNews | Municipal news page and three photo galleries |
| 24.00 s | 28.00 s | eGOVpay | Government payment gateway screen |
| 28.00 s | 34.13 s | Five-service overview | Five service wordmarks around the seal |
| 34.13 s | 38.00 s | Welcome to Digital Sablayan | Official marks and finale photo hold |

## Quick Start (Live Event)
Double-click **`scripts/start_ceremony.bat`** or run:
```powershell
.\gesture-activation\.venv\Scripts\python.exe .\gesture-activation\main.py
```
To test camera-disconnected fallback mode:
```powershell
.\gesture-activation\.venv\Scripts\python.exe .\gesture-activation\main.py --no-camera --windowed
```

## Rebuild the ceremony

The soundtrack edit and scene cues live in `assets/audio/launch-edit.json`. The artwork is listed in [ASSET_MANIFEST.md](ASSET_MANIFEST.md). Render from the project root using the local tools.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\render_all.ps1
```

## Key Documents
- **[STORYBOARD.md](STORYBOARD.md)** — Complete 9-scene visual and camera breakdown
- **[AUDIO_CUE_SHEET.md](AUDIO_CUE_SHEET.md)** — Stems, timecode sync sheet, and loudness targets
- **[EVENT_OPERATOR_GUIDE.md](EVENT_OPERATOR_GUIDE.md)** — Live stage checklist, controls, and emergency fallback
- **[ASSET_MANIFEST.md](ASSET_MANIFEST.md)** — Artwork and soundtrack provenance
- **[VALIDATION_REPORT.md](VALIDATION_REPORT.md)** — Actual FFprobe, loudness, visual QA, and pytest results
