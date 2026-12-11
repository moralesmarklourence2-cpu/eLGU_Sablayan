"""
eLGU Sablayan — Audio Production & Mastering Pipeline
=====================================================
Generates and masters all required audio deliverables:
  - output/audio/eLGU_Sablayan_AI_Voice.wav
  - output/audio/eLGU_Sablayan_Standby_Ambience.wav
  - output/audio/eLGU_Sablayan_Final_Audio.wav
  - output/audio/stems/*.wav
  - output/audio/beat_map.json

The launch edit uses the source, in-point and accent frames specified in
assets/audio/launch-edit.json. The voice master is reused for offline rebuilds.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, filtfilt, sosfilt

SR = 48000
DURATION = 38.0
N_SAMPLES = int(SR * DURATION)

ROOT = Path(__file__).resolve().parent.parent
ASSETS_AUDIO = ROOT / "assets" / "audio"
OUT_AUDIO = ROOT / "output" / "audio"
STEMS_DIR = OUT_AUDIO / "stems"
MOTION_DIR = ROOT / "motion-graphics"


def find_ffmpeg_tools() -> tuple[str, str]:
    """Locate ffmpeg and ffprobe (preferring project-local node_modules binaries)."""
    ffmpeg_local = MOTION_DIR / "node_modules" / "ffmpeg-static" / "ffmpeg.exe"
    ffprobe_local = (
        MOTION_DIR / "node_modules" / "ffprobe-static" / "bin" / "win32" / "x64" / "ffprobe.exe"
    )
    ffmpeg = str(ffmpeg_local) if ffmpeg_local.exists() else "ffmpeg"
    ffprobe = str(ffprobe_local) if ffprobe_local.exists() else "ffprobe"
    return ffmpeg, ffprobe


def write_wav_stereo(path: Path, data: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    clipped = np.clip(data, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    wavfile.write(str(path), sr, pcm)


def bandpass(sig: np.ndarray, low: float, high: float, sr: int = SR, order: int = 3) -> np.ndarray:
    sos = butter(order, [low / (sr / 2), high / (sr / 2)], btype="band", output="sos")
    return sosfilt(sos, sig, axis=0)


def lowpass(sig: np.ndarray, cutoff: float, sr: int = SR, order: int = 3) -> np.ndarray:
    sos = butter(order, cutoff / (sr / 2), btype="low", output="sos")
    return sosfilt(sos, sig, axis=0)


def highpass(sig: np.ndarray, cutoff: float, sr: int = SR, order: int = 2) -> np.ndarray:
    sos = butter(order, cutoff / (sr / 2), btype="high", output="sos")
    return sosfilt(sos, sig, axis=0)


def simple_reverb(stereo: np.ndarray, decay: float = 0.32, wet: float = 0.22, sr: int = SR) -> np.ndarray:
    """Clean multi-tap stereo Schroeder-style diffuse reverb."""
    out = stereo.copy()
    delays_l = [int(sr * d) for d in (0.029, 0.043, 0.067, 0.103, 0.149)]
    delays_r = [int(sr * d) for d in (0.031, 0.047, 0.071, 0.109, 0.157)]
    wet_buf = np.zeros_like(stereo)
    for idx, (dl, dr) in enumerate(zip(delays_l, delays_r)):
        g = decay ** (idx + 1)
        if dl < len(stereo):
            wet_buf[dl:, 0] += stereo[:-dl, 0] * g
        if dr < len(stereo):
            wet_buf[dr:, 1] += stereo[:-dr, 1] * g
    wet_buf = lowpass(wet_buf, 6500.0, sr)
    return out * (1.0 - wet) + wet_buf * wet


def place(buf: np.ndarray, clip: np.ndarray, start_sec: float, gain: float = 1.0) -> None:
    """Mix a mono or stereo clip into stereo buffer at start_sec."""
    idx = int(round(start_sec * SR))
    if idx >= len(buf) or idx < 0:
        return
    if clip.ndim == 1:
        clip = np.stack([clip, clip], axis=1)
    end = min(len(buf), idx + len(clip))
    length = end - idx
    if length > 0:
        buf[idx:end] += clip[:length] * gain


async def generate_tts_edge(text: str, mp3_path: Path) -> bool:
    """Generate controlled futuristic male AI voice via edge-tts."""
    try:
        import edge_tts

        communicate = edge_tts.Communicate(
            text=text,
            voice="en-US-AndrewNeural",
            rate="-4%",
            pitch="-6Hz",
        )
        await communicate.save(str(mp3_path))
        return mp3_path.exists() and mp3_path.stat().st_size > 1000
    except Exception as exc:
        print(f"[audio] edge-tts unavailable ({exc}); will try local Windows SAPI fallback.")
        return False


def generate_tts_sapi(text: str, wav_path: Path) -> bool:
    """Offline fallback using Windows System.Speech."""
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = -1; "
        f"$s.SetOutputToWaveFile('{str(wav_path)}'); "
        f"$s.Speak('{text}'); "
        "$s.Dispose();"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
    )
    return res.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 1000


def build_ai_voice(ffmpeg: str) -> tuple[np.ndarray, float]:
    """Generate and process the AI voiceover: 'Mayor Bong found. eLGU activated.'"""
    raw_mp3 = STEMS_DIR / "_voice_raw.mp3"
    raw_wav = STEMS_DIR / "_voice_raw.wav"
    STEMS_DIR.mkdir(parents=True, exist_ok=True)

    text = "Mayor Bong found. eLGU activated."
    ok = asyncio.run(generate_tts_edge(text, raw_mp3))
    if ok:
        subprocess.run(
            [ffmpeg, "-y", "-i", str(raw_mp3), "-ar", str(SR), "-ac", "1", str(raw_wav)],
            check=True,
            capture_output=True,
        )
    else:
        ok = generate_tts_sapi(text, raw_wav)
        if not ok:
            raise RuntimeError("Failed to synthesize AI voiceover with both edge-tts and SAPI.")
        # Resample to 48kHz mono
        tmp = STEMS_DIR / "_voice_sapi_48k.wav"
        subprocess.run(
            [ffmpeg, "-y", "-i", str(raw_wav), "-ar", str(SR), "-ac", "1", str(tmp)],
            check=True,
            capture_output=True,
        )
        tmp.replace(raw_wav)

    sr_in, data = wavfile.read(str(raw_wav))
    sig = data.astype(np.float64) / 32768.0
    if sig.ndim > 1:
        sig = sig.mean(axis=1)

    # Trim leading/trailing silence cleanly
    thresh = 0.012
    nz = np.where(np.abs(sig) > thresh)[0]
    if len(nz) > 0:
        pad_pre = int(0.04 * SR)
        pad_post = int(0.14 * SR)
        start = max(0, nz[0] - pad_pre)
        end = min(len(sig), nz[-1] + pad_post)
        sig = sig[start:end]

    # Subtle futuristic AI vocal processing (clear, intelligible, authoritative)
    # 1. High-pass at 95 Hz to remove mud
    sig = highpass(sig, 95.0, SR)
    # 2. Gentle presence boost around 2.8 kHz
    presence = bandpass(sig, 2200.0, 4800.0, SR, order=2)
    sig = sig + 0.28 * presence
    # 3. Subtle stereo micro-chorus / robotic sheen (12% wet, 7ms & 11ms offsets)
    d1, d2 = int(0.007 * SR), int(0.011 * SR)
    left = sig.copy()
    right = sig.copy()
    left[d1:] += 0.14 * sig[:-d1]
    right[d2:] += 0.14 * sig[:-d2]
    stereo = np.stack([left, right], axis=1)
    # 4. Soft knee compression for broadcast clarity
    stereo = np.tanh(stereo * 1.45) / np.tanh(1.45)
    # 5. Subtle holographic room ambience
    stereo = simple_reverb(stereo, decay=0.28, wet=0.14, sr=SR)
    # Normalize peak to -1.5 dBFS
    peak = np.max(np.abs(stereo)) + 1e-9
    stereo = stereo / peak * 0.84

    # Clean up temp files
    for p in (raw_mp3, raw_wav):
        if p.exists():
            p.unlink()

    voice_path = OUT_AUDIO / "eLGU_Sablayan_AI_Voice.wav"
    write_wav_stereo(voice_path, stereo, SR)
    write_wav_stereo(STEMS_DIR / "ai_voice.wav", stereo, SR)
    return stereo, len(stereo) / SR


def synth_standby_ambience(duration: float = 30.0) -> np.ndarray:
    """Seamlessly loopable 30s Midnight Civic Tech ambient pad."""
    n = int(SR * duration)
    t = np.linspace(0, duration, n, endpoint=False)

    # Harmonic D-minor-9 pad with slow breathing LFO (periodic over 30s for seamless loop)
    freqs = [73.42, 110.0, 146.83, 220.0, 261.63, 329.63]  # D2, A2, D3, A3, C4, E4
    weights = [0.35, 0.24, 0.22, 0.14, 0.08, 0.06]
    left = np.zeros(n)
    right = np.zeros(n)
    for i, (f, w) in enumerate(zip(freqs, weights)):
        # Snap to exact integer cycles over `duration` for seamless looping
        f_loop = round(f * duration) / duration
        lfo_l = 0.72 + 0.28 * np.sin(2 * np.pi * ((i + 1) / duration) * t)
        lfo_r = 0.72 + 0.28 * np.sin(2 * np.pi * ((i + 1) / duration) * t + 0.9)
        phase_l = 2 * np.pi * f_loop * t
        phase_r = 2 * np.pi * f_loop * t + 0.15 * (i + 1)
        left += w * lfo_l * np.sin(phase_l)
        right += w * lfo_r * np.sin(phase_r)

    # Subtle high crystalline telemetry pulse every 3 seconds
    for k in range(int(duration // 3)):
        ts = k * 3.0 + 0.5
        dur_p = 1.6
        np_s = int(dur_p * SR)
        tp = np.linspace(0, dur_p, np_s, endpoint=False)
        env = np.sin(np.pi * tp / dur_p) ** 2 * np.exp(-tp * 1.8)
        ping = 0.035 * env * np.sin(2 * np.pi * (880.0 if k % 2 == 0 else 1174.66) * tp)
        idx = int(ts * SR)
        if idx + np_s <= n:
            left[idx : idx + np_s] += ping * 0.85
            right[idx : idx + np_s] += ping * 1.0

    stereo = np.stack([left, right], axis=1)
    stereo = lowpass(stereo, 2600.0, SR)
    stereo = stereo / (np.max(np.abs(stereo)) + 1e-9) * 0.18
    write_wav_stereo(OUT_AUDIO / "eLGU_Sablayan_Standby_Ambience.wav", stereo, SR)
    write_wav_stereo(STEMS_DIR / "standby_ambience.wav", stereo, SR)
    return stereo


def synth_scanning_sfx_and_confirmation() -> tuple[np.ndarray, np.ndarray]:
    """Opening 00:00–00:05 electronic scanning cues, telemetry clicks, and lock chime."""
    scan = np.zeros((N_SAMPLES, 2))
    confirm = np.zeros((N_SAMPLES, 2))

    # 0.00–1.30s: Futuristic holographic radar sweep + crisp micro-clicks
    t_sweep = np.linspace(0, 1.35, int(1.35 * SR), endpoint=False)
    freq_sweep = 280.0 * np.exp(t_sweep * 1.45)
    phase = 2 * np.pi * np.cumsum(freq_sweep) / SR
    env_sweep = np.sin(np.pi * t_sweep / 1.35) ** 1.2
    sweep_l = 0.14 * env_sweep * np.sin(phase)
    sweep_r = 0.14 * env_sweep * np.sin(phase + 0.4)
    place(scan, np.stack([sweep_l, sweep_r], axis=1), 0.05)

    # Telemetry clicks during lock-on
    for ct in (0.18, 0.34, 0.50, 0.66, 0.82, 0.96, 1.08):
        tc = np.linspace(0, 0.025, int(0.025 * SR), endpoint=False)
        click = np.exp(-tc * 180.0) * np.sin(2 * np.pi * 2400.0 * tc) * 0.22
        place(scan, click, ct)

    # Subtle low-end system power hum (0.00–4.95s)
    t_hum = np.linspace(0, 4.95, int(4.95 * SR), endpoint=False)
    hum_env = np.minimum(1.0, t_hum / 0.4) * np.minimum(1.0, (4.95 - t_hum) / 0.25)
    hum = 0.11 * hum_env * (np.sin(2 * np.pi * 55.0 * t_hum) + 0.4 * np.sin(2 * np.pi * 110.0 * t_hum))
    place(scan, hum, 0.0)

    # 1.15s: Dual-tone digital confirmation chime ("GESTURE CONFIRMED")
    for idx_n, (f_note, t_off) in enumerate([(880.0, 1.12), (1318.51, 1.26)]):
        tn = np.linspace(0, 0.65, int(0.65 * SR), endpoint=False)
        env = np.minimum(1.0, tn / 0.008) * np.exp(-tn * 5.2)
        tone = 0.24 * env * (np.sin(2 * np.pi * f_note * tn) + 0.25 * np.sin(2 * np.pi * f_note * 2 * tn))
        place(confirm, tone, t_off)

    # 4.30–5.00s: Rising energy charge leading into Scene 02 impact at 5.00s
    t_rise = np.linspace(0, 0.72, int(0.72 * SR), endpoint=False)
    f_rise = 120.0 + 980.0 * (t_rise / 0.72) ** 2.4
    ph_rise = 2 * np.pi * np.cumsum(f_rise) / SR
    env_rise = (t_rise / 0.72) ** 1.8
    riser = 0.28 * env_rise * np.sin(ph_rise)
    place(confirm, riser, 4.28)

    scan = simple_reverb(scan, decay=0.25, wet=0.16)
    confirm = simple_reverb(confirm, decay=0.32, wet=0.22)
    write_wav_stereo(STEMS_DIR / "scanning_sfx.wav", scan, SR)
    write_wav_stereo(STEMS_DIR / "confirmation_tone.wav", confirm, SR)
    return scan, confirm


def synth_whoosh(dur: float = 0.65, f_start: float = 180.0, f_end: float = 1200.0) -> np.ndarray:
    rng = np.random.default_rng(42)
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    noise = rng.standard_normal((n, 2))
    filt = bandpass(noise, f_start, f_end, SR, order=2)
    env = np.sin(np.pi * t / dur) ** 1.6
    # Add harmonic glide
    glide = np.sin(2 * np.pi * np.cumsum(np.linspace(f_start, f_end * 0.45, n)) / SR) * 0.25
    out = filt * env[:, None] * 0.35 + glide[:, None] * env[:, None] * 0.16
    return out


def synth_impact(dur: float = 2.6, sub_freq: float = 55.0, bright: float = 1.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    # Pitch-drop sub boom
    f_sub = sub_freq * (1.0 + 1.4 * np.exp(-t * 16.0))
    ph = 2 * np.pi * np.cumsum(f_sub) / SR
    sub = np.sin(ph) * np.exp(-t * 2.1) * 0.78

    # Transient punch + metallic shimmer
    rng = np.random.default_rng(7)
    burst = lowpass(rng.standard_normal((n, 2)), 2400.0 * bright, SR) * np.exp(-t * 12.0)[:, None] * 0.38
    chord = (
        0.16 * np.sin(2 * np.pi * 146.83 * t)
        + 0.12 * np.sin(2 * np.pi * 220.0 * t)
        + 0.10 * np.sin(2 * np.pi * 293.66 * t)
        + 0.08 * np.sin(2 * np.pi * 369.99 * t)  # F#4 major lift shimmer
    ) * np.exp(-t * 1.45) * bright
    stereo = np.stack([sub + chord, sub + chord], axis=1) + burst
    return simple_reverb(stereo, decay=0.42, wet=0.28)


def synth_procedural_soundtrack() -> tuple[np.ndarray, dict]:
    """
    Rights-cleared original cinematic launch score (120 BPM, 00:05.00 to 00:38.00).
    Clearly flagged as a placeholder/temporary score so the official licensed track
    can be dropped into assets/audio/main_soundtrack.wav at any time.
    """
    music = np.zeros((N_SAMPLES, 2))
    bpm = 120.0
    beat_sec = 60.0 / bpm  # 0.500s

    # Chord progression per 2-second bar starting at t=5.0s:
    # 5-9s (Awakening): Dm - Bb
    # 9-13s (eLCR): F - C
    # 13-17s (BPCO): Dm - Bb
    # 17-21s (eCedula): Gm - A7sus4
    # 21-25s (eNews): Bb - C
    # 25-29s (eGOVpay): Dm - C/E
    # 29-34s (Ecosystem crescendo): Bb - C - Dm - A (building)
    # 34-38s (Grand Finale): D Major (heroic resolution + tail!)
    bars = [
        (5.0, 2.0, [73.42, 146.83, 220.0, 293.66, 349.23], 0.72),   # Dm
        (7.0, 2.0, [58.27, 116.54, 174.61, 233.08, 293.66], 0.78),  # Bb
        (9.0, 2.0, [87.31, 174.61, 220.0, 261.63, 349.23], 0.80),   # F
        (11.0, 2.0, [65.41, 130.81, 196.0, 261.63, 329.63], 0.80),  # C
        (13.0, 2.0, [73.42, 146.83, 220.0, 293.66, 349.23], 0.82),  # Dm
        (15.0, 2.0, [58.27, 116.54, 174.61, 233.08, 293.66], 0.84), # Bb
        (17.0, 2.0, [98.00, 196.00, 233.08, 293.66, 392.00], 0.84), # Gm
        (19.0, 2.0, [55.00, 110.00, 164.81, 220.00, 293.66], 0.86), # A7sus4
        (21.0, 2.0, [58.27, 116.54, 174.61, 233.08, 293.66], 0.88), # Bb
        (23.0, 2.0, [65.41, 130.81, 196.00, 261.63, 329.63], 0.90), # C
        (25.0, 2.0, [73.42, 146.83, 220.00, 293.66, 349.23], 0.92), # Dm
        (27.0, 2.0, [82.41, 130.81, 196.00, 261.63, 329.63], 0.95), # C/E
        (29.0, 2.0, [58.27, 116.54, 174.61, 233.08, 349.23], 1.00), # Bb (crescendo)
        (31.0, 1.5, [65.41, 130.81, 196.00, 261.63, 392.00], 1.08), # C
        (32.5, 1.5, [55.00, 110.00, 164.81, 220.00, 329.63], 1.16), # A (climax lift)
        (34.0, 4.0, [73.42, 146.83, 220.00, 293.66, 369.99, 440.00], 1.15),  # D Major Finale
    ]

    for start, dur, freqs, level in bars:
        n = int(dur * SR)
        t = np.linspace(0, dur, n, endpoint=False)
        is_finale = start >= 34.0

        # Warm orchestral synth strings + brass pad
        pad_l = np.zeros(n)
        pad_r = np.zeros(n)
        for i, f in enumerate(freqs):
            detune = 1.0 + (0.0022 if i % 2 == 0 else -0.0022)
            # Soft saw-like harmonic richness (fundamental + 2nd + 3rd)
            s_l = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2 * t) + 0.14 * np.sin(2 * np.pi * f * 3 * t)
            s_r = np.sin(2 * np.pi * f * detune * t + 0.2) + 0.35 * np.sin(2 * np.pi * f * detune * 2 * t) + 0.14 * np.sin(2 * np.pi * f * detune * 3 * t)
            w = 0.22 if i == 0 else 0.13
            pad_l += w * s_l
            pad_r += w * s_r

        if is_finale:
            env = np.minimum(1.0, t / 0.06) * np.exp(-t * 0.72)
            # Ensure clean tail fade to zero at 38.0s
            tail_fade = np.minimum(1.0, (dur - t) / 0.6)
            env *= np.clip(tail_fade, 0.0, 1.0)
        else:
            env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.10)

        pad = np.stack([pad_l, pad_r], axis=1) * env[:, None] * level * 0.42
        pad = lowpass(pad, 3600.0 if not is_finale else 4800.0, SR)
        place(music, pad, start)

        # Driving 16th-note cinematic tech ostinato (00:05–00:34)
        if not is_finale:
            step = 0.125  # 16th note at 120 BPM
            steps_count = int(round(dur / step))
            arp_notes = freqs[1:]
            for s_idx in range(steps_count):
                st = start + s_idx * step
                note_f = arp_notes[s_idx % len(arp_notes)] * (2.0 if s_idx % 4 == 2 else 1.0)
                tn = np.linspace(0, 0.12, int(0.12 * SR), endpoint=False)
                n_env = np.minimum(1.0, tn / 0.005) * np.exp(-tn * 22.0)
                accent = 1.25 if s_idx % 4 == 0 else 0.72
                tone = 0.11 * level * accent * n_env * (
                    np.sin(2 * np.pi * note_f * tn) + 0.3 * np.sin(2 * np.pi * note_f * 2 * tn)
                )
                pan = 0.35 if s_idx % 2 == 0 else 0.65
                place(music, np.stack([tone * (1 - pan), tone * pan], axis=1), st)

        # Cinematic pulse kick on beats (00:05–00:34)
        if not is_finale:
            beats_in_bar = int(round(dur / beat_sec))
            for b_idx in range(beats_in_bar):
                bt = start + b_idx * beat_sec
                tk = np.linspace(0, 0.28, int(0.28 * SR), endpoint=False)
                fk = 48.0 + 92.0 * np.exp(-tk * 28.0)
                pk = 2 * np.pi * np.cumsum(fk) / SR
                kick_gain = 0.34 * level if b_idx % 2 == 0 else 0.22 * level
                kick = kick_gain * np.sin(pk) * np.exp(-tk * 10.5)
                place(music, kick, bt)

    music = simple_reverb(music, decay=0.38, wet=0.22)
    write_wav_stereo(ASSETS_AUDIO / "main_soundtrack_placeholder.wav", music, SR)
    write_wav_stereo(STEMS_DIR / "main_soundtrack.wav", music, SR)

    beat_map = {
        "source": "PROCEDURAL_PLACEHOLDER_RIGHTS_CLEARED",
        "note": "No authorized soundtrack was supplied in assets/audio/. Replace by adding assets/audio/main_soundtrack.wav and re-running scripts/produce_audio.py.",
        "bpm": bpm,
        "beat_interval_sec": beat_sec,
        "key_impacts_sec": [5.0, 9.0, 13.0, 17.0, 21.0, 25.0, 29.0, 34.0],
        "crescendo_start_sec": 29.0,
        "climax_impact_sec": 34.0,
        "tail_end_sec": 38.0,
    }
    return music, beat_map


def load_launch_music(ffmpeg: str, edit: dict) -> tuple[np.ndarray, dict]:
    source = ASSETS_AUDIO / edit["music_file"]
    raw = subprocess.check_output([
        ffmpeg, "-v", "error", "-ss", str(edit["source_in_sec"]), "-i", str(source),
        "-t", str(DURATION), "-ar", str(SR), "-ac", "2", "-f", "f32le", "-",
    ])
    music = np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy()
    if len(music) != N_SAMPLES:
        raise ValueError("The selected soundtrack excerpt must cover the full launch.")
    # Leave space for the opening voice, then bring the score forward.
    t = np.arange(N_SAMPLES) / SR
    gain = np.interp(t, [0, .35, 1.6, 1.95, 4.7, 5.23, 36.9, 38],
                     [0, .62, .62, .18, .18, .85, .85, 0])
    music *= gain[:, None]
    write_wav_stereo(STEMS_DIR / "main_soundtrack.wav", music, SR)
    return music, {"source": source.name, "source_in_sec": edit["source_in_sec"],
                   "key_impacts_sec": [f / edit["fps"] for f in edit["accent_frames"]]}


def synth_transitions_and_impacts(cues: list[float]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Service transition whooshes, energy pulses, and Scene 02 + Scene 09 impacts."""
    transitions = np.zeros((N_SAMPLES, 2))
    pulses = np.zeros((N_SAMPLES, 2))
    final_imp = np.zeros((N_SAMPLES, 2))

    # Scene 02 Awakening Impact at 5.00s
    place(pulses, synth_impact(dur=2.4, sub_freq=52.0, bright=0.9), cues[0], gain=0.88)

    # Service transitions at 8.75, 12.75, 16.75, 20.75, 24.75, 28.75
    for idx, t_tr in enumerate(t - .25 for t in cues[1:-1]):
        w = synth_whoosh(dur=0.58, f_start=220.0 + idx * 35.0, f_end=1450.0 + idx * 90.0)
        place(transitions, w, t_tr, gain=0.68)
        # Crisp holographic arrival chime on exact scene boundary
        tc = np.linspace(0, 0.45, int(0.45 * SR), endpoint=False)
        f_chime = [587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66][idx]
        chime = 0.14 * np.exp(-tc * 6.0) * np.sin(2 * np.pi * f_chime * tc)
        place(transitions, chime, t_tr + 0.25)

    # Ecosystem convergence pulse at 29.0s + pre-finale riser 32.5–34.0s
    place(pulses, synth_impact(dur=1.8, sub_freq=58.0, bright=0.8), cues[-2], gain=0.65)
    t_r = np.linspace(0, 1.5, int(1.5 * SR), endpoint=False)
    f_r = 160.0 + 1300.0 * (t_r / 1.5) ** 2.2
    ph_r = 2 * np.pi * np.cumsum(f_r) / SR
    riser = 0.26 * (t_r / 1.5) ** 1.7 * np.sin(ph_r)
    place(pulses, riser, cues[-1] - 1.5)

    # Grand Finale Golden Impact at 34.00s with reverberating tail to 38.00s
    place(final_imp, synth_impact(dur=3.9, sub_freq=48.0, bright=1.25), cues[-1], gain=1.05)

    write_wav_stereo(STEMS_DIR / "service_transitions.wav", transitions, SR)
    write_wav_stereo(STEMS_DIR / "energy_pulses.wav", pulses, SR)
    write_wav_stereo(STEMS_DIR / "final_impact.wav", final_imp, SR)
    return transitions, pulses, final_imp


def master_audio(ffmpeg: str, mix_raw: np.ndarray) -> dict:
    """Normalize final master to -15.0 LUFS integrated and -1.0 dBTP via FFmpeg loudnorm."""
    raw_path = STEMS_DIR / "_master_pre_norm.wav"
    final_path = OUT_AUDIO / "eLGU_Sablayan_Final_Audio.wav"
    write_wav_stereo(raw_path, mix_raw, SR)

    # Pass 1: Measure loudness
    p1 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_path),
            "-af",
            "loudnorm=I=-15:TP=-1.0:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stderr = p1.stderr
    j_start = stderr.rfind("{")
    j_end = stderr.rfind("}") + 1
    stats = json.loads(stderr[j_start:j_end])

    # Pass 2: Linear loudnorm using measured stats
    af = (
        f"loudnorm=I=-15:TP=-1.0:LRA=11:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    p2 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_path),
            "-af",
            af,
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            "-t",
            "38.000",
            str(final_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    # Verify final loudness
    p3 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(final_path),
            "-af",
            "loudnorm=I=-15:TP=-1.0:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    s3 = p3.stderr
    final_stats = json.loads(s3[s3.rfind("{") : s3.rfind("}") + 1])
    raw_path.unlink(missing_ok=True)
    return final_stats


def main() -> None:
    OUT_AUDIO.mkdir(parents=True, exist_ok=True)
    STEMS_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_AUDIO.mkdir(parents=True, exist_ok=True)

    ffmpeg, _ = find_ffmpeg_tools()
    print(f"[audio] Using FFmpeg: {ffmpeg}")

    print("[audio] 1/5 Generating AI voiceover ('Mayor Bong found. eLGU activated.')...")
    voice_path = OUT_AUDIO / "eLGU_Sablayan_AI_Voice.wav"
    if voice_path.exists():
        sr, data = wavfile.read(voice_path)
        if sr != SR or data.dtype != np.int16:
            raise ValueError("Expected the project voice master at 48 kHz PCM16")
        voice_clip = data.astype(np.float32) / 32768
        voice_dur = len(data) / SR
    else:
        voice_clip, voice_dur = build_ai_voice(ffmpeg)
    # Position voice so it finishes cleanly around 4.65s–4.85s, right before the 5.00s impact
    voice_start = max(1.35, min(2.05, 4.78 - voice_dur))
    print(f"[audio] Voice duration: {voice_dur:.2f}s -> placed at {voice_start:.2f}s..{voice_start + voice_dur:.2f}s")

    print("[audio] 2/5 Generating 30s loopable standby ambience...")
    synth_standby_ambience(30.0)

    print("[audio] 3/5 Synthesizing scanning SFX, confirmation cues, transitions, and impacts...")
    scan, confirm = synth_scanning_sfx_and_confirmation()
    edit = json.loads((ASSETS_AUDIO / "launch-edit.json").read_text())
    music, beat_map = load_launch_music(ffmpeg, edit)
    transitions, pulses, final_imp = synth_transitions_and_impacts(beat_map["key_impacts_sec"])

    # Mix all stems with controlled headroom
    master_mix = np.zeros((N_SAMPLES, 2))
    master_mix += scan * 0.78
    master_mix += confirm * 0.85
    place(master_mix, voice_clip, voice_start, gain=1.08)
    master_mix += music * 0.92
    master_mix += transitions * 0.30
    master_mix += pulses * 0.48
    master_mix += final_imp * 0.42

    # Gentle safety limiter before loudnorm
    peak = np.max(np.abs(master_mix))
    if peak > 0.95:
        master_mix = master_mix / peak * 0.95

    print("[audio] 5/5 Mastering final stereo WAV (-15 LUFS / -1 dBTP)...")
    final_stats = master_audio(ffmpeg, master_mix)

    beat_map["voiceover_start_sec"] = round(voice_start, 3)
    beat_map["voiceover_end_sec"] = round(voice_start + voice_dur, 3)
    beat_map["loudness_verification"] = {
        "integrated_lufs": final_stats.get("input_i"),
        "true_peak_dbtp": final_stats.get("input_tp"),
        "lra_lu": final_stats.get("input_lra"),
    }
    (OUT_AUDIO / "beat_map.json").write_text(json.dumps(beat_map, indent=2), encoding="utf-8")

    print("[audio] DONE!")
    print(f"  Integrated Loudness: {final_stats.get('input_i')} LUFS")
    print(f"  True Peak:           {final_stats.get('input_tp')} dBTP")
    print(f"  Output Master:       {OUT_AUDIO / 'eLGU_Sablayan_Final_Audio.wav'}")


if __name__ == "__main__":
    main()
