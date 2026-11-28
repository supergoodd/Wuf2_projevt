#!/usr/bin/env python3
"""Rakit hasil render Blender 'Kubus Kakek' jadi video akhir.
Baca frames/ (900 PNG dari blender_scene_rubik.py) -> gambar subtitle karaoke
kuning #ffe07a (logika SAMA seperti render.py versi kartun) -> ffmpeg ->
mux dengan final_audio.wav (60.00 detik, narasi vg_id_m44 + sound bed) ->
rubik-kubus-kakek-3d.mp4 (1080x1920, 15 fps, 60.000000 detik).

Jalankan di VPS, di folder rubik-kubus-kakek-3d/:
    python3 post_blender_rubik.py              # standar
    python3 post_blender_rubik.py --no-subs    # tanpa subtitle
    python3 post_blender_rubik.py --crf 20     # kompresi lebih kecil

Audio (rantai fallback, berurutan):
  1. audio/final_audio.wav (sudah ada, 60.000000 dtk) -> dipakai langsung.
  2. Kalau hilang: jalankan mix_audio.py (butuh audio/n01.mp3..n12.mp3).
  3. Kalau klip mp3 juga hilang: jalankan gen_tts.py
     (/opt/hatch/bin/tts --language id --voice vg_id_m44) lalu mix_audio.py.
  Kalau semua gagal, script berhenti dengan pesan jelas (bukan video bisu).
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 15
TOTAL_FRAMES = 900
YELLOW = (255, 224, 122)  # #ffe07a
WHITE = (255, 255, 255)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
]


def load_font(sz):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    print("PERINGATAN: tidak ada font tebal ditemukan, pakai font bitmap bawaan "
          "(subtitle jadi kecil). Install fonts-dejavu-core di VPS.", flush=True)
    return ImageFont.load_default()


F_SUBT = load_font(46)
F_SUBT_SM = load_font(40)


def load_timeline():
    with open(os.path.join(BASE, "timeline.json")) as f:
        tl = json.load(f)
    scenes = tl["scenes"] if isinstance(tl, dict) else tl
    return scenes


def clip_durations(scenes):
    durs = {}
    for sc in scenes:
        p = os.path.join(BASE, "audio", sc["clip"])
        out = subprocess.check_output(["ffprobe", "-v", "error",
                                       "-show_entries", "format=duration",
                                       "-of", "csv=p=0", p]).decode().strip()
        durs[sc["id"]] = float(out)
    return durs


def karaoke_caption(img, text, clip_start, clip_dur, t):
    """Salinan logika dari render.py versi kartun: kata terucap kuning,
    sisanya putih, kotak gelap di belakang, y mulai 1500 (78%)."""
    if not (clip_start <= t < clip_start + clip_dur) or clip_dur <= 0:
        return
    d = ImageDraw.Draw(img, "RGBA")
    fnt = F_SUBT if len(text) <= 30 else F_SUBT_SM
    words = text.split()
    lines, cur = [], []
    for w in words:
        trial = cur + [w]
        if d.textlength(" ".join(trial), font=fnt) <= 900 or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = [w]
    if cur:
        lines.append(cur)
    lines = lines[:2]
    total_chars = sum(len(w) + 1 for w in words)
    frac = max(0.0, min(1.0, (t - clip_start) / clip_dur))
    spoken_chars = frac * total_chars
    line_h = fnt.size + 16
    y0 = 1500
    acc = 0
    for li, line_words in enumerate(lines):
        lw = d.textlength(" ".join(line_words), font=fnt)
        x = (W - lw) / 2
        y = y0 + li * line_h
        d.rounded_rectangle([x - 20, y - 10, x + lw + 20, y + fnt.size + 12],
                            radius=14, fill=(0, 0, 0, 120))
        for w in line_words:
            wlen = len(w) + 1
            col = YELLOW if acc + wlen <= spoken_chars + 0.5 else WHITE
            d.text((x, y), w, font=fnt, fill=col + (255,),
                   stroke_width=2, stroke_fill=(0, 0, 0, 210))
            x += d.textlength(w + " ", font=fnt)
            acc += wlen


def find_frames(frames_dir):
    """Kembalikan daftar 900 path frame. Error jelas kalau ada yang hilang."""
    paths = []
    missing = []
    for i in range(1, TOTAL_FRAMES + 1):
        p = os.path.join(frames_dir, "frame_%04d.png" % i)
        if os.path.exists(p):
            paths.append(p)
        else:
            missing.append(i)
    if missing:
        # ringkas rentang yang hilang, mis. 1-50, 300, 700-900
        ranges, start, prev = [], missing[0], missing[0]
        for n in missing[1:]:
            if n == prev + 1:
                prev = n
            else:
                ranges.append((start, prev))
                start = prev = n
        ranges.append((start, prev))
        desc = ", ".join("%d" % a if a == b else "%d-%d" % (a, b) for a, b in ranges)
        raise SystemExit(
            "ERROR: %d dari %d frame hilang di %s (hilang: %s).\n"
            "Render dulu sampai lengkap: blender -b --python "
            "blender_scene_rubik.py -- --samples 16" % (len(missing), TOTAL_FRAMES, frames_dir, desc))
    return paths


def ensure_audio(audio_arg):
    """Pastikan ada file audio final 60 detik. Kembalikan path-nya."""
    if audio_arg:
        if os.path.exists(audio_arg):
            return audio_arg
        raise SystemExit("ERROR: file audio --audio tidak ada: %s" % audio_arg)
    wav = os.path.join(BASE, "audio", "final_audio.wav")
    if os.path.exists(wav):
        return wav
    print("final_audio.wav tidak ada — coba buat ulang dari klip mp3 (mix_audio.py)...", flush=True)
    if os.path.exists(os.path.join(BASE, "mix_audio.py")):
        r = subprocess.run([sys.executable, os.path.join(BASE, "mix_audio.py")],
                           cwd=BASE)
        if r.returncode == 0 and os.path.exists(wav):
            return wav
    print("mix gagal / klip mp3 hilang — coba buat ulang TTS (gen_tts.py)...", flush=True)
    if os.path.exists(os.path.join(BASE, "gen_tts.py")):
        r = subprocess.run([sys.executable, os.path.join(BASE, "gen_tts.py")], cwd=BASE)
        if r.returncode == 0:
            r = subprocess.run([sys.executable, os.path.join(BASE, "mix_audio.py")], cwd=BASE)
            if r.returncode == 0 and os.path.exists(wav):
                return wav
    raise SystemExit(
        "ERROR: tidak bisa mendapatkan audio.\n"
        "  1. Pastikan audio/n01.mp3..n12.mp3 ada, lalu jalankan: python3 mix_audio.py\n"
        "  2. Kalau klip mp3 hilang, buat ulang dulu: python3 gen_tts.py\n"
        "     (butuh /opt/hatch/bin/tts --language id --voice vg_id_m44)")


def main():
    import argparse
    p = argparse.ArgumentParser(description="Rakit frame Blender Kubus Kakek jadi mp4")
    p.add_argument("--no-subs", action="store_true", help="lewati subtitle karaoke")
    p.add_argument("--crf", type=int, default=18, help="kualitas x264 (default 18)")
    p.add_argument("--audio", default=None, help="paksa file audio lain (wav/mp3)")
    p.add_argument("--frames-dir", default=os.path.join(BASE, "frames"))
    p.add_argument("--keep-video-only", action="store_true",
                   help="simpan juga video tanpa audio (video_only_3d.mp4)")
    args = p.parse_args()

    scenes = load_timeline()
    durs = clip_durations(scenes)
    print("durasi klip:", {k: round(v, 2) for k, v in durs.items()}, flush=True)
    paths = find_frames(args.frames_dir)
    print("frame lengkap: %d/%d" % (len(paths), TOTAL_FRAMES), flush=True)

    video_only = os.path.join(BASE, "video_only_3d.mp4")
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-an",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "slow",
           "-crf", str(args.crf), video_only]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i, fp in enumerate(paths, start=1):
        t = (i - 1) / FPS
        img = Image.open(fp).convert("RGB")
        if img.size != (W, H):
            img = img.resize((W, H))
        if not args.no_subs:
            sc = next(s for s in scenes if s["start"] <= t < s["start"] + s["dur"])
            karaoke_caption(img, sc["narr"], sc["start"] + 0.4,
                            durs.get(sc["id"], 0), t)
        proc.stdin.write(img.tobytes())
        if i % 100 == 0:
            print("frame %d/%d" % (i, TOTAL_FRAMES), flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit("ERROR: ffmpeg video_only gagal (exit %d)" % proc.returncode)
    print("video_only selesai:", video_only, flush=True)

    audio = ensure_audio(args.audio)
    out = os.path.join(BASE, "rubik-kubus-kakek-3d.mp4")
    cmd = ["ffmpeg", "-y", "-i", video_only, "-i", audio,
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", out]
    r = subprocess.run(cmd)
    if r.returncode != 0:
        raise SystemExit("ERROR: ffmpeg mux audio gagal (exit %d)" % r.returncode)
    if not args.keep_video_only:
        os.remove(video_only)

    # verifikasi akhir
    probe = subprocess.check_output(["ffprobe", "-v", "error",
                                     "-show_entries", "format=duration",
                                     "-show_entries", "stream=width,height",
                                     "-of", "json", out]).decode()
    info = json.loads(probe)
    dur = float(info["format"]["duration"])
    vs = next(s for s in info["streams"] if s.get("width"))
    print("HASIL: %s" % out)
    print("  durasi: %.6f detik (harus 60.000000)" % dur)
    print("  resolusi: %dx%d (harus 1080x1920)" % (vs["width"], vs["height"]))
    print("  ukuran: %d byte" % os.path.getsize(out))
    if abs(dur - 60.0) > 0.01 or (vs["width"], vs["height"]) != (W, H):
        print("PERINGATAN: durasi/resolusi tidak sesuai target — cek log di atas!")
    else:
        print("OK: video akhir sesuai target 60.00 detik, 1080x1920.")


if __name__ == "__main__":
    main()
