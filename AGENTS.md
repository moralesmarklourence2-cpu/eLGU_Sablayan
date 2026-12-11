# AGENTS.md — eLGU Sablayan Launch Project Conventions

- **Primary Rendering Engine:** HyperFrames (`motion-graphics/node_modules/.bin/hyperframes.cmd`) with Three.js (`motion-graphics/components/three-world.js`) and GSAP (`motion-graphics/scenes/timeline.js`).
- **Root Entry Point:** `index.html` at the project root (`elgu-sablayan-launch/index.html`) so all asset URLs stay inside the HyperFrames project root without `../` traversal.
- **Deterministic Rendering:** All 3D animation in `three-world.js` must be a pure function of time `t` (`renderAtTime(t)`) driven by the master paused GSAP timeline (`window.__timelines["root"]`). Never use `Date.now()` or `requestAnimationFrame` for motion state.
- **Audio Mastering:** Run `scripts/produce_audio.py` to rebuild all stems and master WAVs (`48 kHz`, Stereo, `-15 LUFS`, `-1.0 dBTP`).
- **Live Activation:** Never retain or transmit camera video or landmark data. Always preserve operator arming (`A`) and manual Spacebar fallback.
- **Testing:** Run `gesture-activation\.venv\Scripts\python.exe -m pytest -v tests/` after any change to `gesture-activation/` or audio/video outputs.
