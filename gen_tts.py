#!/usr/bin/env python3
"""Kubus Kakek — TTS narasi per shot, voice vg_id_m44 (id).
Output audio/n01..n12.mp3, lalu laporkan durasi tiap klip."""
import os, subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
AUDIO = os.path.join(BASE, "audio")
os.makedirs(AUDIO, exist_ok=True)
TTS = "/opt/hatch/bin/tts"

with open(os.path.join(BASE, "narration.txt")) as f:
    LINES = [l.strip() for l in f if l.strip()]

def main():
    for i, text in enumerate(LINES, 1):
        fname = f"n{i:02d}.mp3"
        out = os.path.join(AUDIO, fname)
        if os.path.exists(out):
            print(f"skip {fname} (ada)", flush=True)
            continue
        subprocess.check_call([TTS, "--language", "id", "--voice", "vg_id_m44",
                               "--text", text, "--output", out])
        d = subprocess.check_output(["ffprobe", "-v", "error",
            "-show_entries", "format=duration", "-of", "csv=p=0", out]).decode().strip()
        print(f"{fname} {float(d):5.2f}s  {text}", flush=True)
    print("DONE tts")

if __name__ == "__main__":
    main()
