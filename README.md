# Kubus Kakek — versi 3D BENARAN (Blender)

Animasi yang sama seperti versi kartun: 12 shot x 5 detik = **60 detik**,
1080x1920 vertikal, 15 fps = **900 frame**. Bedanya: kubus 3x3 BENARAN dari
27 cubie di Blender (Cycles), karakter low-poly Arka & kakek, ruangan kayu
berdebu dengan berkas cahaya jendela.

**Status: PREVIEW.** Video akhir tetap menunggu OK Zhaey sebelum diterbitkan,
sama seperti versi kartunnya.

## Isi folder

| File | Keterangan |
|---|---|
| `blender_scene_rubik.py` | Script Blender: bangun scene + render frame PNG ke `frames/` |
| `post_blender_rubik.py` | Rakit `frames/` + subtitle karaoke + audio jadi `rubik-kubus-kakek-3d.mp4` |
| `timeline.json`, `narration.txt` | Narasi 12 shot (verbatim, jangan diubah) + timing |
| `gen_tts.py`, `mix_audio.py` | Cadangan: buat ulang klip TTS + mix audio kalau `final_audio.wav` hilang |
| `audio/n01.mp3` … `n12.mp3` | Klip narasi TTS (vg_id_m44, dipakai ulang dari versi kartun) |
| `audio/n01.mp3.b64` … `n12.mp3.b64` | Klip di atas dalam bentuk teks base64 — karena GitHub tidak bisa menyimpan mp3 lewat cara ini, decode dulu di VPS (langkah 3) |
| `audio/final_audio.wav` | Audio final 60.000000 detik (narasi + sound bed) — sudah jadi |

## Perintah VPS (tempel di Termius, SATU PER SATU)

Jalankan dari folder repo. VPS: Ubuntu 24.04, Blender 4.0.2, 2 vCPU, tanpa GPU.

### 1. Ambil versi terbaru dari GitHub

```bash
cd ~/Wuf2_projevt && git pull
```

### 2. Masuk ke folder 3D

```bash
cd rubik-kubus-kakek-3d
```

### 3. Decode klip audio (sekali saja)

Klip narasi tersimpan sebagai teks base64 (`.b64`) supaya bisa naik ke
GitHub. Ubah kembali jadi mp3 sebelum render:

```bash
for f in audio/*.mp3.b64; do base64 -d "$f" > "${f%.b64}"; done
ls audio/*.mp3 | wc -l
```

Harus muncul **12**. Kalau `audio/final_audio.wav` belum ada, dibuat
otomatis nanti oleh `post_blender_rubik.py` lewat `mix_audio.py`.

### 4. Prasyarat (sekali saja, kalau belum ada)

```bash
which blender
sudo apt update && sudo apt install -y blender fonts-dejavu-core
blender --version
```

### 5. Cek logika kubus dulu (cepat, tanpa render)

```bash
blender -b --python blender_scene_rubik.py -- --selftest
```

Harus muncul `== selftest kubus LULUS ==`. Kalau ada assert gagal,
JANGAN lanjut render — lapor dulu.

### 6. Test render — 12 frame (1 di tengah tiap shot)

```bash
blender -b --python blender_scene_rubik.py -- --test
```

Selesai sekitar 1–2 menit. **Catat waktu per frame-nya** (lihat log) —
itu patokan waktu render full. Cek hasilnya lewat SFTP di folder
`test_frames/` (12 file `shot01_frame0038.png` … `shot12_frame0863.png`).
Kalau ada yang aneh (kubus melayang, karakter hilang, gelap total),
jangan lanjut ke full render.

### 7. Full render — 900 frame (jalan di background)

```bash
nohup blender -b --python blender_scene_rubik.py -- --samples 16 > render_rubik.log 2>&1 &
```

* `--samples 16` = default (lebih halus). `--samples 8` = ~2x lebih cepat,
  kualitas masih cukup untuk preview.
* **SATU render dalam satu waktu saja** — jangan jalanin bareng render lain.
* Estimasi kasar (belum diukur di VPS ini): 3–6 detik/frame di sample 16
  → 900 frame = **45–90 menit**; sample 8 → **25–45 menit**.
  Ukur dulu dari test render langkah 6 sebelum gas.

### 8. Pantau progres render

```bash
tail -f render_rubik.log
```

Tekan `Ctrl+C` untuk keluar dari pantauan (render tetap jalan).
Cek jumlah frame yang sudah jadi:

```bash
ls frames/ | wc -l
```

Harus sampai **900** (`frame_0001.png` … `frame_0900.png`).

### 9. Rakit jadi video akhir

```bash
python3 post_blender_rubik.py
```

Hasil: `rubik-kubus-kakek-3d.mp4` (1080x1920, 15 fps, 60.00 detik,
subtitle karaoke kuning #ffe07a + audio final). Script ini memverifikasi
sendiri durasi & resolusinya dan mencetak `OK` kalau sesuai target.
Kalau ada frame yang hilang, script berhenti dengan pesan jelas
(frame berapa yang hilang).

Opsi lain:

```bash
python3 post_blender_rubik.py --no-subs   # tanpa subtitle
python3 post_blender_rubik.py --crf 20     # file lebih kecil
```

### 10. Download hasilnya

Ambil `rubik-kubus-kakek-3d.mp4` lewat SFTP dari folder
`~/Wuf2_projevt/rubik-kubus-kakek-3d/`.

## Kalau render putus di tengah

Render bisa dilanjut per rentang frame, misal frame 451–900:

```bash
nohup blender -b --python blender_scene_rubik.py -- --samples 16 --frames 451-900 > render_rubik2.log 2>&1 &
```

Lalu jalankan lagi `python3 post_blender_rubik.py` (butuh 900 frame lengkap).

## Ringkasan isi scene per shot

| Shot | Frame | Isi |
|---|---|---|
| 1 | 1–75 | Kubus acak di meja, close-up, cahaya hangat siang |
| 2 | 76–150 | Arka buka laci tua, kubus di dalam laci + foto kakek |
| 3 | 151–225 | Arka putar kubus 8x, makin acak |
| 4 | 226–300 | Malam, Arka belajar dari HP (layar biru menyala) |
| 5 | 301–375 | Arka putar cepat, 8 gerakan solve pertama |
| 6 | 376–450 | Langkah salah (U) — kubus acak lagi + kilat merah, Arka berpikir |
| 7 | 451–525 | Flashback sepia: kakek menunjuk, Arka kecil mendengarkan |
| 8 | 526–600 | Arka kembali ke meja, fokus |
| 9 | 601–675 | Putaran terakhir R' PELAN (56 frame), sorot gelap di kubus |
| 10 | 676–750 | SOLVED — kubus berputar 25°, cahaya emas |
| 11 | 751–825 | Kotak terbuka, surat + segel lilin merah di samping kubus |
| 12 | 826–900 | Arka angkat tangan gembira, endcard "KUBUS KAKEK" |

Kubus: scramble 20 gerakan legal (seed 42, sama seperti versi kartun),
solve = inversinya. Script assert scramble+solve == SOLVED sebelum render.
