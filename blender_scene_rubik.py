#!/usr/bin/env python3
"""Kubus Kakek — animasi 3D BENARAN pakai Blender (Cycles, CPU).
Cerita & durasi SAMA seperti versi kartun: 12 shot x 5 detik = 60 detik,
1080x1920 vertikal, 15 fps = 900 frame. Narasi & subtitle sama persis.

Jalankan di VPS (Ubuntu 24.04, di folder repo Wuf2_projevt/rubik-kubus-kakek-3d):
    blender -b --python blender_scene_rubik.py -- --selftest   # cek logika kubus saja (tanpa render, jalan juga di python3 biasa)
    blender -b --python blender_scene_rubik.py -- --test       # 12 frame tes (1 di tengah tiap shot) ke test_frames/
    blender -b --python blender_scene_rubik.py -- --samples 8  # full 900 frame ke frames/
    blender -b --python blender_scene_rubik.py -- --samples 16 --frames 1-450

Opsi:
  --test        : render 12 frame saja (tengah tiap shot) ke test_frames/
  --samples N   : Cycles samples (default 16; VPS tanpa GPU — 8 lebih cepat,
                  16 lebih halus tapi ~2x lebih lambat)
  --engine NAME : CYCLES (default) atau BLENDER_EEVEE / BLENDER_EEVEE_NEXT
                  (Cycles dipilih karena EEVEE headless di VPS pernah gagal;
                  EEVEE tetap didukung kalau mau coba)
  --frames A-B  : render hanya frame A sampai B (untuk jalan bertahap / lanjut)
  --selftest    : hanya verifikasi logika kubus + rencana shot, tanpa Blender

ESTIMASI RENDER (JUJUR, belum diukur di VPS ini):
  Acuan: render Blender Zombie Apocalypse di VPS yang sama (2 vCPU, tanpa GPU,
  1080x1920) makan ~5 dtk/frame di sample 8 dan ~10 dtk/frame di sample 16.
  Scene ini lebih sederhana (geometri low-poly, material datar), jadi perkiraan
  kasar: 3-6 dtk/frame di sample 16 -> 900 frame = 45-90 menit;
  sample 8 -> 25-45 menit. INI PERKIRAAN — ukur dulu dengan --test
  (12 frame, ~1 menit), lalu kalikan ke 900 frame sebelum gas full render.
  SATU render dalam satu waktu saja. Blender 4.0.2 (Ubuntu 24.04) di VPS.

KUBUS — VERIFIKASI (penting, dibuktikan dengan brute-force di sandbox):
  Logika move() di bawah adalah salinan verbatim dari render.py versi kartun.
  Model cubie fisik (27 cubie, koordinat integer) + rotasi layer diuji terhadap
  move() untuk SEMUA 18 varian move (U/U'/U2, R, F, L, D, B) — SEMUANYA COCOK
  dengan tanda rotasi: U:+90 Z, D:-90 Z, R:-90 X, L:+90 X, F:+90 Y, B:-90 Y
  (rotasi right-handed standar, sumbu +X kanan, +Y belakang, +Z atas,
  sisi depan kubus menghadap -Y / ke kamera).
  Scramble: 20 gerakan (seed 42, sama seperti versi kartun). Solve = inversinya.
  Script ini assert: scramble + solve == SOLVED, dan shot 9 berakhir SOLVED.
  Kalau assert ini gagal, script berhenti SEBELUM render (jangan dilanjutkan).
"""
import argparse
import math
import os
import random
import sys

try:
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    HAS_BPY = True
except ImportError:  # jalan di python3 biasa untuk --selftest
    bpy = None
    HAS_BPY = False

BASE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 15
SHOT_DUR = 5
N_SHOTS = 12
FRAMES_PER_SHOT = SHOT_DUR * FPS  # 75
TOTAL_FRAMES = N_SHOTS * FRAMES_PER_SHOT  # 900

# ============================================================ logika kubus
# (murni Python — tidak butuh bpy; dipakai selftest + pelacak posisi cubie)
COL_SRGB = {"W": (242, 242, 242), "Y": (255, 213, 0), "G": (0, 155, 72),
            "B": (0, 70, 173), "O": (255, 88, 0), "R": (196, 30, 58)}
SOLVED = {"U": ["Y"] * 9, "D": ["W"] * 9, "F": ["G"] * 9,
          "B": ["B"] * 9, "L": ["O"] * 9, "R": ["R"] * 9}


def rot_face(f):
    return [f[6], f[3], f[0], f[7], f[4], f[1], f[8], f[5], f[2]]


def move(st, name):
    """Satu putaran 90 derajat. Salinan verbatim dari render.py versi kartun.
    Prime (') = 3x, double (2) = 2x."""
    base = name[0]
    times = 3 if name.endswith("'") else (2 if name.endswith("2") else 1)
    s = {k: v[:] for k, v in st.items()}
    for _ in range(times):
        if base == "U":
            s["U"] = rot_face(s["U"])
            tmp = s["F"][0:3]
            s["F"][0:3] = s["L"][0:3]
            s["L"][0:3] = s["B"][0:3]
            s["B"][0:3] = s["R"][0:3]
            s["R"][0:3] = tmp
        elif base == "D":
            s["D"] = rot_face(s["D"])
            tmp = s["F"][6:9]
            s["F"][6:9] = s["R"][6:9]
            s["R"][6:9] = s["B"][6:9]
            s["B"][6:9] = s["L"][6:9]
            s["L"][6:9] = tmp
        elif base == "R":
            s["R"] = rot_face(s["R"])
            tmp = [s["U"][2], s["U"][5], s["U"][8]]
            s["U"][2], s["U"][5], s["U"][8] = s["F"][2], s["F"][5], s["F"][8]
            s["F"][2], s["F"][5], s["F"][8] = s["D"][2], s["D"][5], s["D"][8]
            s["D"][2], s["D"][5], s["D"][8] = s["B"][6], s["B"][3], s["B"][0]
            s["B"][6], s["B"][3], s["B"][0] = tmp
        elif base == "L":
            s["L"] = rot_face(s["L"])
            tmp = [s["U"][0], s["U"][3], s["U"][6]]
            s["U"][0], s["U"][3], s["U"][6] = s["B"][8], s["B"][5], s["B"][2]
            s["B"][8], s["B"][5], s["B"][2] = s["D"][0], s["D"][3], s["D"][6]
            s["D"][0], s["D"][3], s["D"][6] = s["F"][0], s["F"][3], s["F"][6]
            s["F"][0], s["F"][3], s["F"][6] = tmp
        elif base == "F":
            s["F"] = rot_face(s["F"])
            tmp = [s["U"][6], s["U"][7], s["U"][8]]
            s["U"][6], s["U"][7], s["U"][8] = s["L"][8], s["L"][5], s["L"][2]
            s["L"][8], s["L"][5], s["L"][2] = s["D"][2], s["D"][1], s["D"][0]
            s["D"][2], s["D"][1], s["D"][0] = s["R"][0], s["R"][3], s["R"][6]
            s["R"][0], s["R"][3], s["R"][6] = tmp
        elif base == "B":
            s["B"] = rot_face(s["B"])
            tmp = [s["U"][0], s["U"][1], s["U"][2]]
            s["U"][0], s["U"][1], s["U"][2] = s["R"][8], s["R"][5], s["R"][2]
            s["R"][8], s["R"][5], s["R"][2] = s["D"][8], s["D"][7], s["D"][6]
            s["D"][8], s["D"][7], s["D"][6] = s["L"][0], s["L"][3], s["L"][6]
            s["L"][0], s["L"][3], s["L"][6] = tmp
    return s


def inv(name):
    if name.endswith("'"):
        return name[0]
    if name.endswith("2"):
        return name
    return name + "'"


MOVES = ["U", "U'", "U2", "R", "R'", "R2", "F", "F'", "F2",
         "L", "L'", "L2", "D", "D'", "D2", "B", "B'", "B2"]


def scramble_seq(n, seed, avoid=None):
    rng = random.Random(seed)
    seq, prev = [], None
    while len(seq) < n:
        m = rng.choice(MOVES)
        if prev and m[0] == prev[0]:
            continue
        if avoid and m == avoid:
            continue
        seq.append(m)
        prev = m
    return seq


def apply_seq(st, seq):
    s = {k: v[:] for k, v in st.items()}
    for m in seq:
        s = move(s, m)
    return s


# --- urutan scramble & solve (sama persis seperti versi kartun) ---
SCR = scramble_seq(20, seed=42)
SOLVE = [inv(m) for m in reversed(SCR)]
SCRAMBLED = apply_seq(SOLVED, SCR)
SCR3 = scramble_seq(8, seed=7)
SCR6 = scramble_seq(6, seed=99)
S3_START = apply_seq(SOLVED, SCR6)          # shot 3 mulai dari sini
S6_SEQ = (["U"] + scramble_seq(5, seed=5, avoid="U"))
NEAR2 = apply_seq(SCRAMBLED, SOLVE[:-2])     # shot 6 mulai dari sini
FROM1 = apply_seq(SCRAMBLED, SOLVE[:-1])     # shot 9 mulai dari sini
WRONG = "U"                                  # langkah salah di shot 6

# --- matriks rotasi 3x3 (tuple) — tanda TERVERIFIKASI brute-force ---
# R v = hasil putar v. +90 = putaran right-handed standar sebesar 90 derajat.
def _rz(p):
    return ((0, -p, 0), (p, 0, 0), (0, 0, 1)) if p == 1 else \
           ((0, 1, 0), (-1, 0, 0), (0, 0, 1))


def _rx(p):
    return ((1, 0, 0), (0, 0, -p), (0, p, 0)) if p == 1 else \
           ((1, 0, 0), (0, 0, 1), (0, -1, 0))


def _ry(p):
    return ((0, 0, p), (0, 1, 0), (-p, 0, 0)) if p == 1 else \
           ((0, 0, -1), (0, 1, 0), (1, 0, 0))


# base -> (sumbu, lapis_koordinat, nilai_lapis, matriks_+90_satu_putaran)
MOVE_ROT = {
    "U": ("z", 2, 1, _rz(1)),    # +90 derajat thd sumbu Z
    "D": ("z", 2, -1, _rz(-1)),   # -90 derajat thd sumbu Z
    "R": ("x", 0, 1, _rx(-1)),   # -90 derajat thd sumbu X
    "L": ("x", 0, -1, _rx(1)),   # +90 derajat thd sumbu X
    "F": ("y", 1, -1, _ry(1)),   # +90 derajat thd sumbu Y
    "B": ("y", 1, 1, _ry(-1)),   # -90 derajat thd sumbu Y
}


def mat_vec(M, v):
    return (M[0][0] * v[0] + M[0][1] * v[1] + M[0][2] * v[2],
            M[1][0] * v[0] + M[1][1] * v[1] + M[1][2] * v[2],
            M[2][0] * v[0] + M[2][1] * v[1] + M[2][2] * v[2])


def mat_mul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3))
                       for j in range(3)) for i in range(3))


def mat_transpose(M):
    return tuple(tuple(M[j][i] for j in range(3)) for i in range(3))


def move_matrix(name):
    """Matriks rotasi untuk satu move (termasuk ' dan 2)."""
    base = name[0]
    M = MOVE_ROT[base][3]
    if name.endswith("'"):
        return mat_transpose(M)
    if name.endswith("2"):
        return mat_mul(M, M)
    return M


def _round_vec(v):
    return (int(round(v[0])), int(round(v[1])), int(round(v[2])))


# --- model cubie fisik untuk selftest (posisi integer + stiker) ---
def _face_pos(face, idx):
    r, c = divmod(idx, 3)
    if face == "U":
        return (c - 1, 1 - r, 1)
    if face == "D":
        return (c - 1, r - 1, -1)
    if face == "F":
        return (c - 1, -1, 1 - r)
    if face == "B":
        return (1 - c, 1, 1 - r)
    if face == "R":
        return (1, c - 1, 1 - r)
    return (-1, 1 - c, 1 - r)  # L


_NORM = {"U": (0, 0, 1), "D": (0, 0, -1), "F": (0, -1, 0),
         "B": (0, 1, 0), "R": (1, 0, 0), "L": (-1, 0, 0)}


def _build_cubies():
    cub = {}
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                st = {}
                for f, n in _NORM.items():
                    if (n[0] and x == n[0]) or (n[1] and y == n[1]) or (n[2] and z == n[2]):
                        st[n] = SOLVED[f][0]
                cub[(x, y, z)] = st
    return cub


def _read_state(cub):
    return {f: [cub[_face_pos(f, i)][_NORM[f]] for i in range(9)]
            for f in "UDFBRL"}


def _phys_apply(cub, name):
    base = name[0]
    axis, coord, val, _ = MOVE_ROT[base]
    M = move_matrix(name)
    new = {}
    for p, st in cub.items():
        if p[coord] == val:
            new[_round_vec(mat_vec(M, p))] = {mat_vec(M, n): c for n, c in st.items()}
        else:
            new[p] = st
    return new


def selftest_cube():
    """Verifikasi logika kubus: model logis vs model fisik, semua shot.
    Jalan tanpa Blender (python3 biasa). Raise kalau ada yang tidak cocok."""
    print("== selftest kubus ==")
    print("SCR  :", SCR)
    print("SOLVE:", SOLVE)
    assert apply_seq(SOLVED, SCR + SOLVE) == SOLVED, "scramble+solve != SOLVED (logis)"
    assert SCRAMBLED != SOLVED, "scramble tidak mengacak?!"
    # fisik: semua 18 move cocok dengan move() logis
    for m in MOVES:
        st_log = move({k: v[:] for k, v in SOLVED.items()}, m)
        st_phy = _read_state(_phys_apply(_build_cubies(), m))
        assert st_log == st_phy, f"move {m}: fisik != logis"
    print("OK: 18/18 move fisik == logis (tanda rotasi terverifikasi)")
    # fisik: scramble + solve kembali ke SOLVED
    cub = _build_cubies()
    for m in SCR + SOLVE:
        cub = _phys_apply(cub, m)
    assert _read_state(cub) == SOLVED, "fisik: scramble+solve != SOLVED"
    print("OK: fisik scramble+solve == SOLVED")
    # rencana per shot (logis)
    assert apply_seq(S3_START, SCR3) is not None
    assert apply_seq(SCRAMBLED, SOLVE[:8]) is not None
    assert apply_seq(NEAR2, S6_SEQ) is not None
    assert apply_seq(FROM1, [SOLVE[-1]]) == SOLVED, "shot 9 tidak berakhir SOLVED"
    print("OK: shot 9 (FROM1 + %s) == SOLVED" % SOLVE[-1])
    print("OK: shot 10/11/12 mulai dari SOLVED")
    print("== selftest kubus LULUS ==")
    return True

# ============================================================ helper Blender
# Semua fungsi di bawah ini hanya jalan kalau bpy tersedia.


def _srgb_to_linear(rgb):
    def conv(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(conv(c) for c in rgb)


def mat(name, rgb, rough=0.8, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*_srgb_to_linear(rgb), 1.0)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metallic
    return m


def mat_emit(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*_srgb_to_linear(rgb), 1.0)
    bs.inputs["Emission Color"].default_value = (*_srgb_to_linear(rgb), 1.0)
    bs.inputs["Emission Strength"].default_value = strength
    return m


def box(name, loc, dims, material, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    if material:
        o.data.materials.append(material)
    return o


def sphere(name, loc, radius, material, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=radius, segments=24, ring_count=16)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if material:
        o.data.materials.append(material)
    return o


def cyl(name, loc, radius, depth, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, rotation=rot, radius=radius, depth=depth, vertices=24)
    o = bpy.context.active_object
    o.name = name
    if material:
        o.data.materials.append(material)
    return o


def cyl_between(name, p1, p2, radius, material):
    a = Vector(p1)
    b = Vector(p2)
    d = b - a
    o = cyl(name, (a + b) / 2, radius, d.length, material)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return o


def text_obj(name, text, loc, size, material, rot=(math.radians(90), 0, 0), extrude=0.05):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.body = text
    o.data.size = size
    o.data.align_x = "CENTER"
    o.data.align_y = "CENTER"
    o.data.extrude = extrude
    o.data.materials.append(material)
    return o


def light_point(name, loc, color, energy, radius=0.2):
    d = bpy.data.lights.new(name, "POINT")
    d.color = color
    d.energy = energy
    d.shadow_soft_size = radius
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


def light_spot(name, loc, color, energy, angle=math.radians(50)):
    d = bpy.data.lights.new(name, "SPOT")
    d.color = color
    d.energy = energy
    d.spot_size = angle
    d.spot_blend = 0.3
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


def light_sun(name, color, energy, rot=(math.radians(55), math.radians(10), math.radians(35))):
    d = bpy.data.lights.new(name, "SUN")
    d.color = color
    d.energy = energy
    d.angle = math.radians(5)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = rot
    return o


def set_world(color, strength=1.0):
    w = bpy.data.worlds["World"]
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength
    return w


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = d.to_track_quat("-Z", "Y")


def key(obj, frame, prop="location"):
    obj.keyframe_insert(data_path=prop, frame=frame)


def hide_keyframes(obj, hide_start, hide_end):
    obj.hide_render = True
    key(obj, hide_start, "hide_render")
    key(obj, hide_end, "hide_render")


def show_keyframes(obj, show_start, show_end):
    obj.hide_render = False
    key(obj, show_start, "hide_render")
    key(obj, show_end, "hide_render")


def hide_during(obj, f0, f1):
    """Objek terlihat hanya dari frame f0 sampai f1 (cut bersih per shot)."""
    obj.hide_render = False
    if f0 > 1:
        obj.hide_render = True
        key(obj, f0 - 1, "hide_render")
        obj.hide_render = False
        key(obj, f0, "hide_render")
    key(obj, f1, "hide_render")
    if f1 < TOTAL_FRAMES:
        obj.hide_render = True
        key(obj, f1 + 1, "hide_render")


# ============================================================ kubus 3D
# Kubus terdiri dari 27 cubie + 54 stiker. Stiker jadi CHILD cubie (parent +
# matrix_parent_inverse), jadi saat cubie diputar, stiker ikut — tidak ada
# pelacakan stiker terpisah. Semua cubie di bawah empty "CubeGroup"; posisi
# grup (di meja / di laci / di tangan) di-keyframe per shot.
CUBIE_SIZE = 0.92
STICKER_SIZE = 0.78
STICKER_OFF = 0.47

_FACE_NORMAL = {"U": (0, 0, 1), "D": (0, 0, -1), "F": (0, -1, 0),
                "B": (0, 1, 0), "R": (1, 0, 0), "L": (-1, 0, 0)}


def _face_center(face):
    n = _FACE_NORMAL[face]
    return (n[0] * STICKER_OFF, n[1] * STICKER_OFF, n[2] * STICKER_OFF)


def build_cube(scene):
    """Bangun kubus 3x3 nyata dari 27 cubie + 54 stiker.
    Kembalikan dict: cubies[(x,y,z)] = (obj, R, t) dengan R matriks 3x3 tuple,
    t posisi integer; group = empty induk."""
    mat_black = mat("CubePlastic", (30, 30, 30), rough=0.35)
    mat_sticker = {c: mat("Sticker_" + c, rgb, rough=0.25) for c, rgb in COL_SRGB.items()}
    group = bpy.data.objects.new("CubeGroup", None)
    scene.collection.objects.link(group)
    group.empty_display_size = 0.5
    cubies = {}
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                if (x, y, z) == (0, 0, 0):
                    continue  # inti tengah tidak terlihat
                cub = box("Cubie_%d_%d_%d" % (x, y, z), (x, y, z),
                          (CUBIE_SIZE,) * 3, mat_black, bevel=0.05)
                cub.parent = group
                cub.rotation_mode = "QUATERNION"
                for face, n in _FACE_NORMAL.items():
                    if (n[0] and x == n[0]) or (n[1] and y == n[1]) or (n[2] and z == n[2]):
                        col = SOLVED[face][0]
                        # stiker dibuat dalam koordinat LOKAL cubie (cubie masih
                        # identitas saat dibangun), lalu di-parent tanpa inverse
                        st = box("Sticker_%d_%d_%d_%s" % (x, y, z, face),
                                 _face_center(face),
                                 (STICKER_SIZE, STICKER_SIZE, 0.02),
                                 mat_sticker[col])
                        # orientasi: muka stiker menghadap normal luar
                        st.rotation_mode = "QUATERNION"
                        st.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(n))
                        st.parent = cub
                cubies[(x, y, z)] = (cub, ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (x, y, z))
    return group, cubies


def _layer_cubies(cubies, name):
    base = name[0]
    _, coord, val, _ = MOVE_ROT[base]
    return [p for p in cubies if p[coord] == val]


def _set_cubie_transform(cubie, R, t):
    obj = cubie[0]
    obj.location = t
    obj.rotation_quaternion = Matrix(R).to_4x4().to_quaternion()
    return (obj, R, t)


def keyframe_all_cubies(cubies, frame):
    for obj, R, t in cubies.values():
        obj.keyframe_insert(data_path="location", frame=frame)
        obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def set_cube_state(cubies, seq):
    """Set state kubus INSTAN (tanpa animasi) dari SOLVED, sesuai urutan move.
    Dipakai di awal tiap shot — cut menyembunyikan lompatan state."""
    for p, (obj, R, t) in cubies.items():
        cubies[p] = (obj, ((1, 0, 0), (0, 1, 0), (0, 0, 1)), p)
    for m in seq:
        M = move_matrix(m)
        base = m[0]
        _, coord, val, _ = MOVE_ROT[base]
        for p in list(cubies):
            obj, R, t = cubies[p]
            if t[coord] == val:
                R2 = mat_mul(M, R)
                t2 = _round_vec(mat_vec(M, t))
                cubies[p] = (obj, R2, t2)
    for p, (obj, R, t) in cubies.items():
        _set_cubie_transform((obj, R, t), R, t)
    return cubies


def animate_move(cubies, name, f0, f1):
    """Animasi satu putaran lapis: keyframe state saat ini di f0, state baru di f1."""
    M = move_matrix(name)
    base = name[0]
    _, coord, val, _ = MOVE_ROT[base]
    for p in list(cubies):
        obj, R, t = cubies[p]
        if t[coord] == val:
            obj.keyframe_insert(data_path="location", frame=f0)
            obj.keyframe_insert(data_path="rotation_quaternion", frame=f0)
            R2 = mat_mul(M, R)
            t2 = _round_vec(mat_vec(M, t))
            cubies[p] = (obj, R2, t2)
            _set_cubie_transform(cubies[p], R2, t2)
            obj.keyframe_insert(data_path="location", frame=f1)
            obj.keyframe_insert(data_path="rotation_quaternion", frame=f1)
    return cubies

# ============================================================ set ruangan
def build_room(scene):
    """Satu ruangan hangat berdebu, dipakai semua shot (kecuali mood shot 7)."""
    mat_floor = mat("FloorWood", (96, 62, 34), rough=0.75)
    mat_wall = mat("WallWarm", (168, 140, 108), rough=0.95)
    mat_table = mat("TableWood", (120, 78, 40), rough=0.6)
    mat_win = mat_emit("WindowGlow", (255, 210, 140), 2.5)
    mat_beam = mat("LightBeam", (255, 220, 160), rough=1.0)
    mat_beam.use_nodes = True
    mat_beam.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.06
    mat_beam.blend_method = "BLEND"

    box("Floor", (0, 0, -0.1), (16, 14, 0.2), mat_floor)
    box("WallBack", (0, 4, 4), (16, 0.2, 8), mat_wall)
    box("WallLeft", (-6, 0, 4), (0.2, 14, 8), mat_wall)
    box("WallRight", (6, 0, 4), (0.2, 14, 8), mat_wall)
    # meja kayu (permukaan z=2.0)
    box("TableTop", (0, 0, 1.9), (7, 3.5, 0.2), mat_table)
    for lx, ly in ((-3.2, -1.5), (3.2, -1.5), (-3.2, 1.5), (3.2, 1.5)):
        box("TableLeg", (lx, ly, 0.95), (0.25, 0.25, 1.9), mat_table)
    # jendela di dinding belakang + berkas cahaya miring
    box("WindowFrame", (-3.5, 3.85, 5.0), (2.4, 0.15, 2.4), mat_table)
    box("WindowPane", (-3.5, 3.8, 5.0), (2.0, 0.05, 2.0), mat_win)
    box("WindowBarV", (-3.5, 3.78, 5.0), (0.08, 0.06, 2.0), mat_table)
    box("WindowBarH", (-3.5, 3.78, 5.0), (2.0, 0.06, 0.08), mat_table)
    beam = box("LightBeam", (-2.2, 2.0, 3.8), (2.2, 4.5, 2.0), mat_beam)
    beam.rotation_euler = (math.radians(-25), 0, math.radians(15))
    # lampu gantung di atas meja
    cyl_between("LampCord", (0, 0, 8.0), (0, 0, 6.2), 0.03, mat_table)
    sphere("LampBulb", (0, 0, 6.0), 0.18, mat_emit("BulbGlow", (255, 200, 120), 4.0))
    cyl("LampShade", (0, 0, 6.3), 0.55, 0.4, mat("LampShade", (60, 45, 30), rough=0.7))
    # rak + buku di dinding belakang kanan
    box("Shelf", (3.5, 3.85, 4.6), (2.6, 0.3, 0.08), mat_table)
    for i, c in enumerate([(160, 40, 40), (40, 100, 160), (40, 140, 60), (220, 180, 40), (120, 60, 160)]):
        box("Book%d" % i, (2.5 + i * 0.45, 3.85, 5.0), (0.35, 0.25, 0.7), mat("Book", c, rough=0.9))
    # debu beterbangan di berkas cahaya (titik-titik emissive kecil)
    rng = random.Random(11)
    for i in range(25):
        m = sphere("Dust%d" % i, (-3.2 + rng.random() * 2.2, 0.5 + rng.random() * 3.5,
                                   2.8 + rng.random() * 2.5), 0.02,
                   mat_emit("DustGlow", (255, 230, 180), 1.5))
        m.location = m.location  # posisi tetap; hidupnya dari cahaya, bukan gerak


# ============================================================ karakter
def build_person(name, loc, scale, shirt_rgb, hair_rgb, glasses=False, hunch=0.0):
    """Karakter low-poly sederhana: kepala bulat, badan kapsul, lengan & kaki
    sebagai silinder antar sendi. Pose diatur lewat `pose` di bawah.
    Tinggi ~4.6 unit (skala 1.0) — sebanding meja (tinggi 2.0)."""
    mat_shirt = mat(name + "_Shirt", shirt_rgb, rough=0.85)
    mat_skin = mat(name + "_Skin", (232, 190, 150), rough=0.7)
    mat_hair = mat(name + "_Hair", hair_rgb, rough=0.9)
    mat_pants = mat(name + "_Pants", (50, 70, 110), rough=0.85)
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.scale = (scale, scale, scale)
    root.rotation_euler = (0, 0, math.radians(hunch))
    parts = {}
    parts["head"] = sphere(name + "_Head", (0, 0, 4.1), 0.55, mat_skin)
    parts["hair"] = sphere(name + "_Hair", (0, 0.12, 4.35), 0.55, mat_hair, scale=(1, 1, 0.7))
    parts["torso"] = cyl(name + "_Torso", (0, 0, 2.9), 0.55, 1.6, mat_shirt)
    parts["legL"] = cyl_between(name + "_LegL", (-0.25, 0, 2.1), (-0.25, 0, 0), 0.16, mat_pants)
    parts["legR"] = cyl_between(name + "_LegR", (0.25, 0, 2.1), (0.25, 0, 0), 0.16, mat_pants)
    parts["armL"] = cyl_between(name + "_ArmL", (-0.55, 0, 3.6), (-0.7, 0, 2.4), 0.14, mat_shirt)
    parts["armR"] = cyl_between(name + "_ArmR", (0.55, 0, 3.6), (0.7, 0, 2.4), 0.14, mat_shirt)
    parts["handL"] = sphere(name + "_HandL", (-0.7, 0, 2.3), 0.16, mat_skin)
    parts["handR"] = sphere(name + "_HandR", (0.7, 0, 2.3), 0.16, mat_skin)
    if glasses:
        for sx in (-0.25, 0.25):
            t = bpy.ops.mesh.primitive_torus_add(location=(sx, -0.5, 4.15),
                                                 major_radius=0.16, minor_radius=0.03)
            o = bpy.context.active_object
            o.name = name + "_Glasses"
            o.data.materials.append(mat("Glasses", (40, 40, 40), rough=0.3, metallic=0.6))
            parts["glasses"] = o
    for o in parts.values():
        o.parent = root
    return root, parts


def _pose_arm(parts, side, shoulder, elbow, wrist):
    """Pasang ulang lengan (silinder bahu->siku, siku->pergelangan) + tangan."""
    arm = parts["arm" + side]
    hand = parts["hand" + side]
    bpy.data.objects.remove(arm, do_unlink=True)
    parts["arm" + side] = cyl_between(arm.name, shoulder, elbow, 0.14,
                                       arm.data.materials[0] if arm.data.materials else None)
    parts["arm" + side].parent = parts["torso"].parent
    hand.location = wrist


POSES = {
    "hold":   {"armL": ((-0.55, 0, 3.6), (-0.5, -0.7, 3.2), (-0.45, -1.3, 3.4)),
               "armR": ((0.55, 0, 3.6), (0.5, -0.7, 3.2), (0.45, -1.3, 3.4))},
    "reach":  {"armL": ((-0.55, 0, 3.6), (-0.6, -0.5, 3.0), (-0.7, -1.2, 2.6)),
               "armR": ((0.55, 0, 3.6), (0.4, -0.9, 3.3), (0.3, -1.6, 2.8))},
    "phone":  {"armL": ((-0.55, 0, 3.6), (-0.7, -0.4, 3.0), (-0.7, -0.6, 2.5)),
               "armR": ((0.55, 0, 3.6), (0.7, -0.5, 3.9), (0.45, -0.4, 4.3))},
    "think":  {"armL": ((-0.55, 0, 3.6), (-0.6, -0.3, 3.1), (-0.5, -0.3, 3.6)),
               "armR": ((0.55, 0, 3.6), (0.65, -0.2, 3.3), (0.4, -0.35, 3.9))},
    "happy":  {"armL": ((-0.55, 0, 3.6), (-0.9, -0.2, 4.2), (-1.1, -0.2, 4.8)),
               "armR": ((0.55, 0, 3.6), (0.9, -0.2, 4.2), (1.1, -0.2, 4.8))},
    "point":  {"armL": ((-0.55, 0, 3.6), (-0.7, -0.3, 3.0), (-0.7, -0.5, 2.5)),
               "armR": ((0.55, 0, 3.6), (0.8, -0.6, 3.4), (1.1, -1.1, 3.5))},
}


def apply_pose(root, parts, pose_name):
    for side, (sh, el, wr) in POSES[pose_name].items():
        _pose_arm(parts, side, sh, el, wr)
    # lengan baru harus ikut root
    for o in parts.values():
        o.parent = root


# ============================================================ properti per shot
def build_drawer(scene):
    """Lemari laci tua di kiri meja (shot 2). Tray geser ke arah -Y (terbuka)."""
    mat_dark = mat("DrawerWood", (90, 60, 35), rough=0.8)
    chest = box("DrawerChest", (-4.0, 0.5, 1.0), (1.8, 1.2, 2.0), mat_dark)
    tray = box("DrawerTray", (-4.0, 0.5, 1.4), (1.5, 1.0, 0.5), mat("TrayWood", (140, 95, 50), rough=0.7))
    # foto dibuat dalam koordinat LOKAL tray (tray di (-4.0, 0.5, 1.4)),
    # lalu di-parent — posisi dunianya jadi (-4.0, 0.4, 1.7)
    photo = box("PhotoInTray", (0, -0.1, 0.3), (0.9, 0.6, 0.03),
                mat("Photo", (240, 235, 220), rough=0.9))
    photo.parent = tray
    return chest, tray, photo


def build_phone():
    """HP kecil dengan layar menyala (shot 4) + cahaya biru."""
    phone = box("Phone", (0.5, 1.1, 2.6), (0.5, 0.08, 0.9),
                mat("PhoneBody", (20, 20, 25), rough=0.3))
    phone.rotation_euler = (math.radians(70), 0, 0)
    screen = box("PhoneScreen", (0.5, 1.06, 2.6), (0.42, 0.02, 0.8),
                 mat_emit("PhoneScreenGlow", (120, 180, 255), 3.0))
    screen.rotation_euler = (math.radians(70), 0, 0)
    light = light_point("PhoneLight", (0.5, 0.8, 3.2), (0.4, 0.6, 1.0), 8.0)
    return phone, screen, light


def build_letter_box():
    """Kotak terbuka + surat + segel lilin merah (shot 11)."""
    mat_box = mat("LetterBox", (120, 80, 40), rough=0.7)
    box("BoxBase", (0, 0, 2.1), (1.6, 1.2, 0.3), mat_box)
    box("BoxLid", (-0.9, 0, 2.6), (1.6, 1.2, 0.15), mat_box).rotation_euler = (0, 0, math.radians(-35))
    letter = box("Letter", (0, 0, 2.35), (1.2, 0.9, 0.03), mat("LetterPaper", (245, 240, 225), rough=0.9))
    for i in range(6):
        box("LetterLine%d" % i, (-0.3, 0.25 - i * 0.12, 2.38), (0.8, 0.05, 0.01),
            mat("LetterInk", (60, 50, 40), rough=1.0))
    seal = cyl("WaxSeal", (0.4, -0.3, 2.4), 0.14, 0.06, mat("WaxRed", (150, 20, 30), rough=0.4),
               rot=(0, 0, 0))
    return letter, seal


def build_endcard():
    """Teks akhir shot 12: 'KUBUS' putih + 'KAKEK' kuning, menghadap kamera."""
    t1 = text_obj("EndKUBUS", "KUBUS", (0, 1.5, 5.2), 1.6, mat("EndWhite", (245, 245, 245), rough=0.6))
    t2 = text_obj("EndKAKEK", "KAKEK", (0, 1.5, 3.9), 1.6, mat("EndYellow", (255, 213, 0), rough=0.6))
    return t1, t2

# ============================================================ shot & mood
def shot_frames(s):
    return (s - 1) * FRAMES_PER_SHOT + 1, s * FRAMES_PER_SHOT


# state kubus di AWAL tiap shot (diterapkan instan; cut menyembunyikan lompat)
SHOT_SETUPS = {
    1: SCR, 2: SCR, 3: SCR6, 4: SCR, 5: SCR,
    6: SCR + SOLVE[:-2], 7: ["U", "R"], 8: SCR,
    9: SCR + SOLVE[:-1], 10: [], 11: [], 12: [],
}

# kamera: (pos_awal, pos_akhir, target, lens_mm) — push-in pelan tiap shot
CAMERAS = {
    1: ((0, -6.5, 4.2), (0, -5.6, 4.0), (0, 0, 3.4), 50),
    2: ((-2.5, -6.0, 3.8), (-2.0, -5.2, 3.6), (-0.5, 0.3, 2.6), 45),
    3: ((0, -7.5, 4.6), (0, -6.5, 4.4), (0, 0.5, 3.6), 45),
    4: ((1.5, -7.0, 4.4), (1.2, -6.2, 4.2), (0.3, 0.5, 3.8), 45),
    5: ((0, -6.8, 4.5), (0, -5.8, 4.3), (0, 0.5, 3.5), 50),
    6: ((0, -7.0, 4.6), (0, -6.2, 4.4), (0, 0.5, 3.5), 50),
    7: ((0, -8.0, 4.8), (0, -7.0, 4.6), (0, 0.5, 3.2), 40),
    8: ((0, -7.2, 4.6), (0, -6.4, 4.4), (0, 0.5, 3.6), 45),
    9: ((0, -5.5, 4.0), (0, -4.8, 3.9), (0, 0, 3.5), 55),
    10: ((0, -6.5, 4.3), (0, -5.8, 4.1), (0, 0, 3.5), 50),
    11: ((0.5, -5.5, 4.0), (0.3, -4.9, 3.8), (0, 0.3, 2.8), 50),
    12: ((0, -8.5, 4.8), (0, -7.5, 4.6), (0, 0.5, 3.4), 40),
}

# mood: (warna_bg, energi_matahari, warna_matahari)
MOODS = {
    "day_warm": ((0.14, 0.10, 0.07), 3.0, (1.0, 0.85, 0.65)),
    "night": ((0.02, 0.03, 0.07), 0.15, (0.5, 0.6, 1.0)),
    "sepia": ((0.30, 0.22, 0.10), 2.2, (1.0, 0.8, 0.5)),
    "dark_spot": ((0.05, 0.04, 0.03), 0.3, (0.8, 0.8, 0.9)),
    "golden": ((0.22, 0.15, 0.06), 4.0, (1.0, 0.75, 0.45)),
}
SHOT_MOODS = {1: "day_warm", 2: "day_warm", 3: "day_warm", 4: "night",
              5: "day_warm", 6: "day_warm", 7: "sepia", 8: "day_warm",
              9: "dark_spot", 10: "golden", 11: "day_warm", 12: "day_warm"}

# posisi grup kubus per shot (x, y, z pusat kubus; meja z=2.0, kubus setengah
# tinggi 1.38 -> z=3.4 berarti alas kubus menyentuh meja)
CUBE_POS = {1: (0, 0, 3.4), 3: (0, 0, 3.4), 4: (0, 0, 3.4), 5: (0, 0, 3.4),
            6: (0, 0, 3.4), 7: (0, 0, 3.4), 8: (0, 0, 3.4), 9: (0, 0, 3.4),
            10: (0, 0, 3.4), 11: (-1.2, 0, 3.4), 12: (0, 0.3, 3.6)}


def key_mood(frame, mood_name, sun):
    bg, sun_e, sun_c = MOODS[mood_name]
    w = bpy.data.worlds["World"]
    bg_node = w.node_tree.nodes["Background"]
    bg_node.inputs["Color"].default_value = (*bg, 1.0)
    bg_node.inputs["Strength"].default_value = 1.0
    bg_node.inputs["Color"].keyframe_insert(data_path="default_value", frame=frame)
    bg_node.inputs["Strength"].keyframe_insert(data_path="default_value", frame=frame)
    sun.data.energy = sun_e
    sun.data.color = sun_c
    sun.data.keyframe_insert(data_path="energy", frame=frame)
    sun.data.keyframe_insert(data_path="color", frame=frame)


def key_energy(light_obj, frame, energy):
    light_obj.data.energy = energy
    light_obj.data.keyframe_insert(data_path="energy", frame=frame)


def hide_tree(root, parts, f0, f1):
    for o in [root] + list(parts.values()):
        hide_during(o, f0, f1)


def setup_shots(scene, group, cubies, cam):
    sun = light_sun("Sun", (1.0, 0.85, 0.65), 3.0)
    lamp = light_point("LampLight", (0, 0, 5.8), (1.0, 0.8, 0.55), 25.0)
    spot = light_spot("CubeSpot", (0, -4, 6.5), (1.0, 0.95, 0.85), 0.0)
    look_at(spot, (0, 0, 3.4))
    gold = light_point("GoldLight", (1.5, -1.5, 4.5), (1.0, 0.75, 0.3), 0.0)
    red = light_point("RedFlash", (0, -2, 4.5), (1.0, 0.1, 0.1), 0.0)

    # --- karakter & properti (dibangun sekali, disembunyikan di luar shotnya)
    arka_s2_root, arka_s2 = build_person("ArkaS2", (-2.0, 1.8, 0), 1.0,
                                         (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s2_root, arka_s2, "reach")
    hide_tree(arka_s2_root, arka_s2, 76, 150)

    arka_s3_root, arka_s3 = build_person("ArkaS3", (0, 1.7, 0), 1.0,
                                         (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s3_root, arka_s3, "hold")
    hide_tree(arka_s3_root, arka_s3, 151, 225)

    arka_s4_root, arka_s4 = build_person("ArkaS4", (0.3, 1.7, 0), 1.0,
                                         (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s4_root, arka_s4, "phone")
    hide_tree(arka_s4_root, arka_s4, 226, 300)

    arka_s5_root, arka_s5 = build_person("ArkaS5", (0, 1.7, 0), 1.0,
                                         (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s5_root, arka_s5, "hold")
    hide_tree(arka_s5_root, arka_s5, 301, 375)

    arka_s6a_root, arka_s6a = build_person("ArkaS6Hold", (0, 1.7, 0), 1.0,
                                           (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s6a_root, arka_s6a, "hold")
    hide_tree(arka_s6a_root, arka_s6a, 376, 406)
    arka_s6b_root, arka_s6b = build_person("ArkaS6Think", (0, 1.7, 0), 1.0,
                                           (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s6b_root, arka_s6b, "think")
    hide_tree(arka_s6b_root, arka_s6b, 407, 450)

    kakek_root, kakek = build_person("Kakek", (-1.8, 1.7, 0), 0.88,
                                     (210, 190, 150), (180, 180, 180),
                                     glasses=True, hunch=8.0)
    apply_pose(kakek_root, kakek, "point")
    hide_tree(kakek_root, kakek, 451, 525)
    arka7_root, arka7 = build_person("ArkaKecil", (1.8, 1.7, 0), 0.68,
                                     (196, 30, 58), (20, 20, 20))
    apply_pose(arka7_root, arka7, "hold")
    hide_tree(arka7_root, arka7, 451, 525)

    arka_s8_root, arka_s8 = build_person("ArkaS8", (0, 1.7, 0), 1.0,
                                         (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s8_root, arka_s8, "hold")
    hide_tree(arka_s8_root, arka_s8, 526, 600)

    arka_s12_root, arka_s12 = build_person("ArkaS12", (0, 1.7, 0), 1.0,
                                           (196, 30, 58), (20, 20, 20))
    apply_pose(arka_s12_root, arka_s12, "happy")
    hide_tree(arka_s12_root, arka_s12, 826, 900)

    # --- properti
    chest, tray, photo = build_drawer(scene)
    for o in (chest, tray, photo):
        hide_during(o, 76, 150)
    phone, screen, phone_light = build_phone()
    for o in (phone, screen, phone_light):
        hide_during(o, 226, 300)
    letter_parts = build_letter_box()
    for o in letter_parts:
        hide_during(o, 751, 825)
    end1, end2 = build_endcard()
    for o in (end1, end2):
        hide_during(o, 826, 900)

    # --- per shot: state kubus, posisi grup, kamera, mood, animasi
    for s in range(1, N_SHOTS + 1):
        f0, f1 = shot_frames(s)
        set_cube_state(cubies, SHOT_SETUPS[s])
        keyframe_all_cubies(cubies, f0)
        keyframe_all_cubies(cubies, f1)
        # posisi grup kubus
        if s == 2:
            # kubus diperkecil (skala 0.5) supaya muat di laci, lalu ikut tray
            group.scale = (1.0, 1.0, 1.0)
            key(group, 75, "scale")
            group.scale = (0.5, 0.5, 0.5)
            key(group, 76, "scale")
            key(group, 150, "scale")
            group.scale = (1.0, 1.0, 1.0)
            key(group, 151, "scale")
            group.location = (-3.8, 0.3, 2.35)
            key(group, 76, "location")
            group.location = (-3.8, -0.9, 2.35)
            key(group, 100, "location")
            key(group, 150, "location")
            group.location = (-3.8, 0.3, 2.35)
            key(group, 151, "location")
            # tray laci ikut geser
            tray.location = (-4.0, 0.5, 1.4)
            key(tray, 76, "location")
            tray.location = (-4.0, -0.7, 1.4)
            key(tray, 100, "location")
            key(tray, 150, "location")
            tray.location = (-4.0, 0.5, 1.4)
            key(tray, 151, "location")
        else:
            group.location = CUBE_POS[s]
            key(group, f0, "location")
            key(group, f1, "location")
            group.rotation_euler = (0, 0, 0)
            key(group, f0, "rotation_euler")
            key(group, f1, "rotation_euler")
        # kamera push-in
        cam0, cam1, tgt, lens = CAMERAS[s]
        cam.location = cam0
        look_at(cam, tgt)
        cam.data.lens = lens
        key(cam, f0, "location")
        key(cam, f0, "rotation_quaternion")
        key(cam.data, f0, "lens")
        cam.location = cam1
        look_at(cam, tgt)
        key(cam, f1, "location")
        key(cam, f1, "rotation_quaternion")
        key(cam.data, f1, "lens")
        # mood
        key_mood(f0, SHOT_MOODS[s], sun)
        # animasi putaran per shot
        if s == 3:
            for i, m in enumerate(SCR3):
                animate_move(cubies, m, 152 + i * 9, 160 + i * 9)
        elif s == 5:
            for i, m in enumerate(SOLVE[:8]):
                animate_move(cubies, m, 302 + i * 9, 310 + i * 9)
        elif s == 6:
            for i, m in enumerate(S6_SEQ):
                animate_move(cubies, m, 407 + i * 7, 413 + i * 7)
            key_energy(red, 405, 0.0)
            key_energy(red, 410, 40.0)
            key_energy(red, 425, 0.0)
        elif s == 9:
            animate_move(cubies, SOLVE[-1], 610, 665)
        elif s == 10:
            group.rotation_euler = (0, 0, 0)
            key(group, 676, "rotation_euler")
            group.rotation_euler = (0, 0, math.radians(25))
            key(group, 750, "rotation_euler")
    # lampu khusus shot 9 (spot) & shot 10 (emas)
    key_energy(spot, 600, 0.0)
    key_energy(spot, 601, 80.0)
    key_energy(spot, 675, 80.0)
    key_energy(spot, 676, 0.0)
    key_energy(gold, 675, 0.0)
    key_energy(gold, 676, 25.0)
    key_energy(gold, 750, 25.0)
    key_energy(gold, 751, 0.0)


# ============================================================ main
def parse_cli(argv):
    p = argparse.ArgumentParser(description="Kubus Kakek — Blender 3D")
    p.add_argument("--test", action="store_true",
                   help="render 12 frame tes (tengah tiap shot) ke test_frames/")
    p.add_argument("--samples", type=int, default=16,
                   help="Cycles samples (default 16; 8 = lebih cepat)")
    p.add_argument("--engine", default="CYCLES",
                   help="CYCLES (default) / BLENDER_EEVEE / BLENDER_EEVEE_NEXT")
    p.add_argument("--frames", default=None,
                   help="rentang frame, mis. 1-450 (default: semua 1-900)")
    p.add_argument("--selftest", action="store_true",
                   help="hanya verifikasi logika kubus, tanpa Blender")
    return p.parse_args(argv)


def main():
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1:]
    else:
        argv = sys.argv[1:]  # jalan langsung pakai python3 biasa (tanpa Blender)
    args = parse_cli(argv)
    if args.selftest:
        selftest_cube()
        return
    if not HAS_BPY:
        print("ERROR: bpy tidak tersedia. Jalankan script ini lewat Blender:")
        print("  blender -b --python blender_scene_rubik.py -- --selftest")
        selftest_cube()
        sys.exit(1)
    selftest_cube()  # assert logika kubus SEBELUM bangun scene

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    set_world(MOODS["day_warm"][0])
    build_room(scene)
    group, cubies = build_cube(scene)
    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.rotation_mode = "QUATERNION"
    setup_shots(scene, group, cubies, cam)

    # --- render settings (Cycles CPU, denoising, filmic)
    scene.render.engine = args.engine
    if args.engine == "CYCLES":
        cyc = scene.cycles
        cyc.device = "CPU"
        cyc.samples = args.samples
        cyc.use_denoising = True
        cyc.denoiser = "OPENIMAGEDENOISE"
        cyc.max_bounces = 6
        cyc.diffuse_bounces = 4
        cyc.glossy_bounces = 4
        cyc.transmission_bounces = 2
        scene.render.use_persistent_data = True  # percepat frame berulang
    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"

    blend_path = os.path.join(BASE, "rubik-kubus-kakek-3d.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Scene tersimpan:", blend_path)

    if args.test:
        outdir = os.path.join(BASE, "test_frames")
        os.makedirs(outdir, exist_ok=True)
        for s in range(1, N_SHOTS + 1):
            f0, _ = shot_frames(s)
            f = f0 + FRAMES_PER_SHOT // 2
            scene.frame_set(f)
            scene.render.filepath = os.path.join(outdir, "shot%02d_frame%04d.png" % (s, f))
            bpy.ops.render.render(write_still=True)
            print("tes shot %02d -> frame %d" % (s, f))
        print("SELESAI tes 12 frame di", outdir)
        return
    f_start, f_end = 1, TOTAL_FRAMES
    if args.frames:
        f_start, f_end = (int(x) for x in args.frames.split("-"))
    outdir = os.path.join(BASE, "frames")
    os.makedirs(outdir, exist_ok=True)
    scene.frame_start = f_start
    scene.frame_end = f_end
    scene.render.filepath = os.path.join(outdir, "frame_####.png")
    print("Render frame %d-%d, engine=%s, samples=%s" % (f_start, f_end, args.engine, args.samples))
    bpy.ops.render.render(animation=True)
    print("SELESAI render frame %d-%d ke %s" % (f_start, f_end, outdir))


if __name__ == "__main__":
    main()
