#!/usr/bin/env python3
"""Kubus Kakek — mix audio final: pad hangat + klip TTS (mulai shot+0.4 dtk)
+ klik stiker saat solve (t=20-25, 40-45) + lonceng solved (t=45) +
desis kertas surat (t=50). Output: final_audio.wav (44.1kHz stereo, 60 dtk)."""
import json, os, subprocess
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
AUDIO = os.path.join(BASE, "audio")
SR = 44100

with open(os.path.join(BASE, "timeline.json")) as f:
    tl = json.load(f)
T = tl["total"]
N = int(T * SR)
mix = np.zeros(N, dtype=np.float64)
t = np.arange(N) / SR

# ---------- bed: pad hangat C mayor (C3, E4, G4, C5 pelan) ----------
def pad(freqs, amp):
    s = np.zeros(N)
    for fq in freqs:
        s += np.sin(2 * np.pi * fq * t)
    return s * amp / max(1, len(freqs))

# akor berubah pelan: C (0-20) -> Am (20-30) -> F (30-45) -> C (45-60)
def chord_env(t0, t1):
    e = np.zeros(N)
    i0, i1 = int(t0 * SR), int(t1 * SR)
    e[i0:i1] = 1.0
    f = int(1.5 * SR)
    e[i0:i0+f] *= np.linspace(0, 1, f)
    e[i1-f:i1] *= np.linspace(1, 0, f)
    return e

mix += pad([130.81, 261.63, 329.63, 392.00], 0.055) * chord_env(0, 21)
mix += pad([110.00, 261.63, 329.63, 440.00], 0.05) * chord_env(20, 31)
mix += pad([87.31, 261.63, 349.23, 440.00], 0.05) * chord_env(30, 46)
mix += pad([130.81, 261.63, 329.63, 523.25], 0.06) * chord_env(45, 60)
# detak lembut 0.1 Hz
mix *= (0.9 + 0.1 * np.sin(2 * np.pi * 0.1 * t))

# ---------- klik stiker: blip pendek 1400 Hz ----------
def click(at, amp=0.22):
    i0 = int(at * SR)
    L = int(0.06 * SR)
    tt = np.arange(L) / SR
    mix[i0:i0+L] += np.sin(2 * np.pi * 1400 * tt) * np.exp(-tt * 90) * amp

for at in [21.0, 22.0, 23.0, 24.0, 24.5, 41.0, 42.0, 43.0, 44.0]:
    click(at)
click(24.8, 0.3)

# ---------- lonceng solved (t=45): E5 -> G5 ----------
for fq, at in [(659.25, 45.0), (783.99, 45.35), (1046.5, 45.7)]:
    i0 = int(at * SR)
    L = int(1.2 * SR)
    tt = np.arange(L) / SR
    mix[i0:i0+L] += (np.sin(2 * np.pi * fq * tt)
                     + 0.4 * np.sin(2 * np.pi * fq * 2 * tt)) * np.exp(-tt * 3.2) * 0.16

# ---------- desis kertas (t=50.3): noise halus ----------
rng = np.random.default_rng(11)
i0 = int(50.3 * SR)
L = int(0.5 * SR)
noise = rng.standard_normal(L)
# moving average kasar (vectorized)
k = np.ones(40) / 40
sm = np.convolve(noise, k, mode="same")
mix[i0:i0+L] += sm * 0.25 * np.exp(-np.arange(L) / SR * 6)

def load_mp3(path):
    out = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path,
                                   "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"])
    return np.frombuffer(out, dtype=np.float32).astype(np.float64)

# ---------- klip TTS ----------
for sc in tl["scenes"]:
    a = load_mp3(os.path.join(AUDIO, sc["clip"]))
    i0 = int((sc["start"] + 0.4) * SR)
    i1 = min(N, i0 + len(a))
    mix[i0:i1] += a[:i1 - i0] * 0.95

# ---------- normalisasi + fade ----------
peak = np.max(np.abs(mix))
print("peak sebelum normalisasi:", round(float(peak), 3))
mix *= (0.85 / peak)
fi = int(0.3 * SR)
mix[:fi] *= np.linspace(0, 1, fi)
mix[-fi:] *= np.linspace(1, 0, fi)
stereo = np.stack([mix, mix], axis=1)
pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
import wave
with wave.open(os.path.join(BASE, "final_audio.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("final_audio.wav ditulis, durasi", T, "detik")
