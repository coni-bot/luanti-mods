#!/usr/bin/env python3
"""Models, textures and spawn-egg icons for the `tierpark` mod.

Four animals, each a lofted body from tools/meshkit.py (10 units = 1 node,
faces +Z, y = 0 is the ground):
  hai          — shark, countershaded hide, gill slits, caudal fin
  schildkroete — mini turtle, domed shell with scutes on a small body
  flamingo     — wader with S-neck, long thin legs, folded wings
  eidechse     — big lizard, banded hide, dorsal crest, long whip tail

Run: python3 tools/gen_tiere_assets.py
Writes into tierpark/models and tierpark/textures.
"""

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import meshkit as mk
from meshkit import (Atlas, Mesh, blade, catmull, disc, fin, hide, keyed,
                     limb, mix, smoothstep, stripe_bands, tube, value_noise,
                     vadd, vlerp, vmul, vsub)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "tierpark")
MODELS = os.path.join(MOD, "models")
TEXTURES = os.path.join(MOD, "textures")

TEX = 256
BASE_RECTS = {
    "skin": (0, 0, 255, 191),
    "fin": (0, 192, 127, 255),
    "horn": (128, 192, 191, 255),
    "eye": (192, 192, 239, 239),
    "slot": (192, 240, 239, 255),
}
TURTLE_RECTS = {
    "shell": (0, 0, 255, 111),
    "skin": (0, 116, 255, 191),
    "fin": (0, 192, 127, 255),
    "horn": (128, 192, 191, 255),
    "eye": (192, 192, 239, 239),
    "slot": (192, 240, 239, 255),
}


# ---------------------------------------------------------------- textures
def paint_shark_skin(size, pal, seed):
    stops = [(0.00, pal["dorsal"]), (0.35, pal["flank"]),
             (0.62, pal["flank_light"]), (0.80, pal["belly"]), (1.00, pal["belly"])]
    return hide(size, stops, seed, grain=3.0, mottle=0.16, patches=10, folds=2)


def paint_fin(size, pal, seed):
    w, h = size
    rng = np.random.default_rng(seed)
    rows = np.zeros((h, w, 3), dtype=np.float32)
    for x in range(w):
        t = x / max(1, w - 1)
        c = mix(pal["fin_root"], pal["fin_edge"], t ** 0.8)
        rows[:, x, :] = np.array(c, dtype=np.float32)
    rows *= (0.93 + 0.14 * value_noise(w, h, 7, rng, 2))[:, :, None]
    rows += rng.normal(0.0, 2.6, size=(h, w, 1))
    img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    # fin rays
    for i in range(9):
        y = (i + 0.5) * h / 9
        d.line((0, y, w, y + rng.uniform(-1, 1)), fill=(20, 24, 28, 40), width=1)
    d.line((w - 1, 0, w - 1, h), fill=pal["fin_edge"] + (150,), width=2)
    return img


def paint_shell(size, pal, seed):
    """Turtle carapace: scute grid with seams and growth rings."""
    w, h = size
    rng = np.random.default_rng(seed)
    img = Image.new("RGBA", (w, h), pal["shell_edge"] + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w - 1, h - 1), fill=pal["shell_base"])
    cols, rows = 5, 4
    cw, ch = w / cols, h / rows
    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            x1, y1 = x0 + cw, y0 + ch
            inset = 1.6
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            tone = mix(pal["shell_base"], pal["shell_light"], 0.25 + 0.45 * rng.random())
            d.rounded_rectangle((x0 + inset, y0 + inset, x1 - inset, y1 - inset),
                                radius=2, fill=tone, outline=pal["shell_seam"], width=1)
            # growth rings inside the scute
            for k in range(2):
                f = 0.62 - k * 0.2
                d.ellipse((cx - cw * f / 2, cy - ch * f / 2,
                           cx + cw * f / 2, cy + ch * f / 2),
                          outline=mix(tone, pal["shell_seam"], 0.5) + (120,), width=1)
    add_grain(img, rng, 4)
    return img


def paint_feathers(size, pal, seed):
    """Flamingo plumage: soft streaks along the feather direction."""
    w, h = size
    rng = np.random.default_rng(seed)
    rows = np.zeros((h, w, 3), dtype=np.float32)
    for y in range(h):
        rows[y, :, :] = np.array(
            mk.gradient(w, y / max(1, h - 1), [(0.0, pal["feather_back"]),
                                               (0.4, pal["feather"]),
                                               (0.75, pal["feather_light"]),
                                               (1.0, pal["feather_light"])]),
            dtype=np.float32)
    rows *= (0.95 + 0.12 * value_noise(w, h, 5, rng, 2))[:, :, None]
    img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    for _ in range(260):
        x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
        ln = rng.uniform(3, 9)
        tone = (255, 255, 255, 22) if rng.random() < 0.6 else (60, 20, 30, 26)
        d.line((x0, y0, x0 + rng.uniform(-1.5, 1.5), y0 + ln), fill=tone, width=1)
    return img


def paint_flight_feathers(size, pal, seed):
    w, h = size
    rng = np.random.default_rng(seed)
    d = None
    img = Image.new("RGBA", (w, h), pal["flight"] + (255,))
    d = ImageDraw.Draw(img)
    for i in range(9):
        y = (i + 0.5) * h / 9
        d.line((0, y, w, y * 0.98 + rng.uniform(-2, 2)),
               fill=pal["flight_dark"] + (110,), width=2)
        d.line((0, y + 2, w, y + 2), fill=(255, 255, 255, 30), width=1)
    add_grain(img, rng, 3)
    return img


def paint_beak(size, pal, seed):
    w, h = size
    rng = np.random.default_rng(seed)
    rows = np.zeros((h, w, 3), dtype=np.float32)
    for x in range(w):
        t = x / max(1, w - 1)
        c = mix(pal["beak"], pal["beak_tip"], smoothstep(min(1.0, t * 1.25)))
        rows[:, x, :] = np.array(c, dtype=np.float32)
    rows += rng.normal(0.0, 2.0, size=(h, w, 1))
    img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    for i in range(14):
        y = i * h / 14
        d.line((0, y, w, y), fill=(0, 0, 0, 24), width=1)
    return img


def paint_lizard_skin(size, pal, seed):
    stops = [(0.00, pal["dorsal"]), (0.30, pal["flank"]),
             (0.55, pal["flank_light"]), (0.80, pal["belly"]), (1.00, pal["belly"])]
    img = hide(size, stops, seed, grain=4.2, mottle=0.34, patches=26, folds=7)
    if pal.get("band"):
        img = stripe_bands(img, pal["band"], count=9, jitter=3.0, alpha=52)
    return img


def paint_slot(size, pal, seed):
    img = Image.new("RGBA", size, (16, 12, 12, 255))
    add_grain(img, np.random.default_rng(seed), 6)
    return img


def paint_eye(size, pal, seed=None):
    w, h = size
    img = Image.new("RGBA", (w, h), (22, 18, 16, 255))
    d = ImageDraw.Draw(img)
    cx, cy = w / 2.0, h / 2.0
    rx, ry = w * 0.44, h * 0.42
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(8, 7, 6, 255))
    d.ellipse((cx - rx * 0.86, cy - ry * 0.86, cx + rx * 0.86, cy + ry * 0.86),
              fill=pal["iris"])
    for i in range(4):
        t = i / 3.0
        rr = rx * (0.78 - 0.62 * t)
        d.ellipse((cx - rr, cy - rr * 0.95, cx + rr, cy + rr * 0.95),
                  fill=mix(pal["iris"], pal["iris_light"], 0.3 + 0.55 * t))
    if pal.get("slit", True):
        d.ellipse((cx - w * 0.09, cy - ry * 0.75, cx + w * 0.09, cy + ry * 0.75),
                  fill=(10, 8, 7, 255))
        d.ellipse((cx - w * 0.12, cy - h * 0.1, cx + w * 0.12, cy + h * 0.1),
                  fill=(10, 8, 7, 255))
    else:
        d.ellipse((cx - rx * 0.34, cy - ry * 0.34, cx + rx * 0.34, cy + ry * 0.34),
                  fill=(10, 8, 7, 255))
    d.ellipse((cx - rx * 0.4, cy - ry * 0.55, cx - rx * 0.05, cy - ry * 0.18),
              fill=(255, 255, 255, 220))
    return img


def add_grain(img, rng, amount):
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            d = int(rng.normal(0, amount))
            px[x, y] = (max(0, min(255, r + d)), max(0, min(255, g + d)),
                        max(0, min(255, b + d)), a)


def stable_seed(s):
    return sum((i + 1) * ord(c) for i, c in enumerate(s)) % 97


def build_texture(atlas, pal, painters):
    img = atlas.blank()
    for name, fn in painters.items():
        x, y, w, h = atlas.box(name)
        img.paste(fn((w, h), pal, pal["seed"] + stable_seed(name)), (x, y))
    return img


# ---------------------------------------------------------------- palettes
PALETTES = {
    "hai": dict(
        seed=5,
        dorsal=(58, 74, 84), flank=(96, 112, 122), flank_light=(168, 180, 188),
        belly=(236, 240, 242),
        fin_root=(52, 66, 76), fin_edge=(28, 36, 44),
        beak=(200, 200, 200), beak_tip=(240, 240, 240),
        iris=(30, 34, 40), iris_light=(120, 140, 155), slit=True,
    ),
    "schildkroete": dict(
        seed=13,
        dorsal=(52, 74, 44), flank=(78, 104, 58), flank_light=(120, 148, 86),
        belly=(206, 200, 150), band=(40, 58, 34),
        shell_base=(120, 96, 52), shell_light=(168, 138, 74),
        shell_seam=(64, 48, 24), shell_edge=(88, 72, 40),
        fin_root=(96, 120, 70), fin_edge=(64, 84, 48),
        beak=(214, 204, 156), beak_tip=(232, 226, 190),
        iris=(240, 196, 90), iris_light=(255, 232, 160), slit=False,
    ),
    "flamingo": dict(
        seed=27,
        dorsal=(214, 118, 128), flank=(238, 152, 158),
        flank_light=(250, 188, 190), belly=(252, 214, 210),
        feather_back=(206, 108, 120), feather=(236, 148, 154),
        feather_light=(252, 196, 194),
        flight=(48, 44, 48), flight_dark=(28, 26, 30),
        fly_root=(196, 96, 108), fly_edge=(236, 150, 156),
        beak=(246, 208, 196), beak_tip=(40, 38, 40),
        iris=(250, 226, 150), iris_light=(255, 246, 210), slit=False,
    ),
    "eidechse": dict(
        seed=41,
        dorsal=(74, 84, 44), flank=(112, 122, 62), flank_light=(158, 162, 92),
        belly=(214, 206, 156), band=(48, 54, 30),
        fin_root=(150, 120, 52), fin_edge=(112, 88, 36),
        beak=(206, 196, 160), beak_tip=(236, 230, 208),
        iris=(236, 168, 60), iris_light=(255, 214, 130), slit=True,
    ),
}



def poly_fin(mesh, atlas, tex, pts, thick=0.07, facing=(1.0, 0.0, 0.0)):
    """Fan-filled flat fin with a slim rim, so it reads as a solid limb."""
    for i in range(1, len(pts) - 1):
        mesh.tri(pts[0], pts[i], pts[i + 1],
                 atlas.uv(tex, 0.12, 0.2), atlas.uv(tex, 0.9, 0.5),
                 atlas.uv(tex, 0.12, 0.8), outward=facing)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        tube(mesh, [a, b], 2, lambda t: (thick, thick), sides=4, atlas=atlas,
             tex=tex, cap=False)



def surface_x(ctrl, rk, n, z_target, y_target):
    """Approximate half-width of a lofted body at (z, y), for surface details."""
    spine = catmull(ctrl, n)
    best = min(range(len(spine)), key=lambda i: abs(spine[i][2] - z_target))
    cx, cy, _ = spine[best]
    t = best / n
    rx, ry = keyed(rk, t)
    dy = (y_target - cy) / max(1e-6, ry)
    dy = max(-0.96, min(0.96, dy))
    return cx + rx * math.sqrt(1.0 - dy * dy)


# ---------------------------------------------------------------- sharks
def build_hai(atlas):
    m = Mesh()
    ctrl = [(0, 7.4, 13.4), (0, 7.8, 9.0), (0, 8.0, 4.0), (0, 8.0, -1.0),
            (0, 7.6, -6.0), (0, 7.2, -9.8)]
    rk = [(0.00, (0.42, 0.38)), (0.12, (1.30, 1.12)), (0.30, (2.15, 1.82)),
          (0.50, (2.28, 1.92)), (0.70, (1.70, 1.44)), (0.85, (1.02, 0.88)),
          (1.00, (0.40, 0.34))]
    tube(m, ctrl, 34, lambda t: keyed(rk, t), sides=18, power=2.1,
         atlas=atlas, tex="skin", tex_side="skin", belly=0.94, u_per_tex=13.0)

    # mouth: dark crescent under the snout, with teeth
    mouth = [(0, 6.62, 10.1), (0, 6.45, 11.6), (0, 6.55, 12.4)]
    tube(m, mouth, 8, lambda t: (1.02 * (1 - 0.5 * t), 0.26), sides=8,
         atlas=atlas, tex="slot", cap=False)
    for s in (-1, 1):
        # teeth sit inside the mouth, pointing up into the dark opening
        for i in range(7):
            t = i / 6.0
            blade(m, (s * (0.66 - 0.42 * t), 6.42, 10.6 + t * 2.0),
                  (s * (0.66 - 0.42 * t), 6.86, 10.62 + t * 2.0), 0.045,
                  atlas=atlas, tex="horn")
        # gill slits on the actual flank surface
        for i in range(5):
            z = 7.60 - i * 0.80
            xs = surface_x(ctrl, rk, 34, z, 8.0)
            disc(m, (s * (xs + 0.02), 8.00, z), (s * 0.99, 0.05, 0.0), 0.10, 0.60,
                 atlas=atlas, tex="slot", sides=8, dome=0.0)
        # eyes on the flank, larger
        xs = surface_x(ctrl, rk, 34, 11.2, 8.45)
        disc(m, (s * (xs + 0.01), 8.45, 11.2), (s * 0.94, 0.24, 0.24), 0.34, 0.28,
             atlas=atlas, tex="eye", sides=10)
        # nostrils at the snout tip
        disc(m, (s * 0.42, 7.35, 13.25), (s * 0.25, 0.35, 0.9), 0.10, 0.08,
             atlas=atlas, tex="slot", sides=6, dome=0.0)
        # pectoral fin: broad, swept back, rounded tip
        poly_fin(m, atlas, "fin",
                 [(s * 1.80, 7.50, 3.60), (s * 2.15, 6.45, 0.40),
                  (s * 4.30, 5.70, -1.60), (s * 6.40, 5.35, -3.10)],
                 thick=0.09, facing=(s, 0.2, 0.0))
        # pelvic fin
        poly_fin(m, atlas, "fin",
                 [(s * 1.05, 6.50, -4.10), (s * 1.30, 6.00, -5.70),
                  (s * 2.30, 5.55, -6.90), (s * 2.60, 5.40, -7.30)],
                 thick=0.07, facing=(s, 0.2, 0.0))

    # dorsal fin: tall swept sail, curved trailing edge
    poly_fin(m, atlas, "fin",
             [(0, 9.90, 2.10), (0, 9.20, -3.60), (0, 11.40, -5.40),
              (0, 13.10, -4.70)], thick=0.09)
    # second dorsal
    poly_fin(m, atlas, "fin",
             [(0, 9.25, -3.40), (0, 8.95, -6.30), (0, 10.70, -6.50)],
             thick=0.06)
    # anal fin
    poly_fin(m, atlas, "fin",
             [(0, 6.45, -7.00), (0, 6.30, -8.90), (0, 4.90, -8.50)],
             thick=0.06)
    # caudal fin: long upper lobe, short lower lobe, membrane between
    poly_fin(m, atlas, "fin",
             [(0, 7.65, -9.40), (0, 7.10, -11.60), (0, 10.40, -14.10),
              (0, 12.80, -15.10)], thick=0.09)
    poly_fin(m, atlas, "fin",
             [(0, 7.25, -11.10), (0, 7.00, -12.40), (0, 4.90, -13.80),
              (0, 3.50, -13.40)], thick=0.09)
    poly_fin(m, atlas, "fin",
             [(0, 7.35, -10.30), (0, 7.10, -11.80), (0, 8.70, -13.30)],
             thick=0.07)
    return m


# ---------------------------------------------------------------- turtles
def build_schildkroete(atlas):
    m = Mesh()
    # carapace: wide, low dome, flat bottom
    shell = [(0, 1.50, -2.60), (0, 1.65, -1.20), (0, 1.75, 0.60),
             (0, 1.70, 2.10), (0, 1.55, 2.80)]
    srk = [(0.00, (0.95, 0.55)), (0.18, (2.00, 1.20)), (0.45, (2.30, 1.40)),
           (0.72, (2.20, 1.32)), (1.00, (1.15, 0.75))]
    tube(m, shell, 16, lambda t: keyed(srk, t), sides=18, power=2.7,
         atlas=atlas, tex="shell", tex_side="skin", belly=0.30,
         u_range=(0.04, 0.96))

    # neck + head, raised so it is visible from the front
    limb(m, [(0, 1.45, 2.45), (0, 1.70, 3.35), (0, 1.85, 4.00)],
         [0.60, 0.52, 0.48], sides=10, atlas=atlas, tex="skin")
    head = [(0, 1.85, 3.90), (0, 1.92, 4.55), (0, 1.85, 5.20)]
    hrk = [(0.0, (0.62, 0.56)), (0.5, (0.58, 0.52)), (1.0, (0.36, 0.32))]
    tube(m, head, 8, lambda t: keyed(hrk, t), sides=12, power=2.4,
         atlas=atlas, tex="skin")
    for s in (-1, 1):
        disc(m, (s * 0.47, 2.10, 4.72), (s * 0.94, 0.2, 0.3), 0.17, 0.15,
             atlas=atlas, tex="eye", sides=8)
        disc(m, (s * 0.16, 1.90, 5.22), (s * 0.2, 0.2, 0.95), 0.05, 0.04,
             atlas=atlas, tex="slot", sides=6, dome=0.0)
        # legs
        for z, back in ((3.20, False), (-1.80, True)):
            knee = (s * 1.85, 0.95, z + (0.5 if not back else -0.4))
            foot = (s * 2.10, 0.22, z + (0.9 if not back else -0.8))
            limb(m, [(s * 1.35, 1.30, z), knee, foot], [0.60, 0.46, 0.36],
                 sides=8, atlas=atlas, tex="skin")
            for c in (-0.22, 0.0, 0.22):
                blade(m, (foot[0] + c, 0.22, foot[2] + 0.28),
                      (foot[0] + c * 1.4, 0.12, foot[2] + 0.62), 0.05,
                      atlas=atlas, tex="horn")
    # tail
    limb(m, [(0, 1.20, -2.70), (0, 1.05, -3.40)], [0.24, 0.09], sides=6,
         atlas=atlas, tex="skin")
    return m


# ---------------------------------------------------------------- flamingo
def build_flamingo(atlas):
    m = Mesh()
    body = [(0, 8.55, -3.80), (0, 8.80, -1.40), (0, 8.92, 1.20), (0, 8.80, 3.20)]
    brk = [(0.00, (1.10, 1.05)), (0.28, (1.62, 1.55)), (0.62, (1.68, 1.62)),
           (1.00, (1.02, 0.98))]
    tube(m, body, 18, lambda t: keyed(brk, t), sides=16, power=2.2,
         atlas=atlas, tex="skin", u_per_tex=12.0)

    # S-neck and head
    neck = [(0, 9.55, 2.60), (0, 11.40, 3.40), (0, 13.30, 2.70),
            (0, 13.90, 1.85)]
    nrk = [(0.0, (0.62, 0.60)), (0.45, (0.42, 0.40)), (1.0, (0.40, 0.38))]
    tube(m, neck, 18, lambda t: keyed(nrk, t), sides=12, power=2.0,
         atlas=atlas, tex="skin")
    head = [(0, 13.90, 1.70), (0, 13.95, 2.40), (0, 13.85, 2.85)]
    hrk = [(0.0, (0.44, 0.42)), (0.6, (0.42, 0.38)), (1.0, (0.30, 0.26))]
    tube(m, head, 8, lambda t: keyed(hrk, t), sides=10, power=2.2,
         atlas=atlas, tex="skin")
    # down-curved bill
    bill = [(0, 13.80, 2.85), (0, 13.62, 3.55), (0, 13.30, 3.95), (0, 13.02, 4.00)]
    brk2 = [(0.0, (0.34, 0.30)), (0.55, (0.30, 0.26)), (1.0, (0.16, 0.14))]
    tube(m, bill, 10, lambda t: keyed(brk2, t), sides=8, atlas=atlas, tex="horn")
    for s in (-1, 1):
        disc(m, (s * 0.34, 14.05, 2.25), (s * 0.9, 0.28, 0.3), 0.15, 0.13,
             atlas=atlas, tex="eye", sides=8)
        # folded wing plates
        wing = [(s * 1.55, 9.55, 1.60), (s * 1.85, 9.10, -0.60),
                (s * 1.70, 8.55, -2.70)]
        limb(m, wing, [0.42, 0.62, 0.34], sides=8, atlas=atlas, tex="skin")
        # flight-feather fringe
        fin(m, (s * 1.70, 8.60, -2.60), (s * 1.55, 7.55, -2.95),
            (s * 1.30, 7.70, -4.30), atlas=atlas, tex="fin")
        fin(m, (s * 1.55, 7.55, -2.95), (s * 1.45, 7.10, -3.60),
            (s * 1.20, 7.30, -4.60), atlas=atlas, tex="fin")
        # legs: knee bends backwards, only the shin is visible above the water
        hip = (s * 0.75, 7.90, 0.20)
        knee = (s * 0.80, 4.30, -0.55)
        ankle = (s * 0.80, 0.80, 0.10)
        limb(m, [hip, knee, ankle], [0.24, 0.17, 0.15], sides=8, atlas=atlas,
             tex="skin")
        # webbed foot
        fin(m, (s * 0.55, 0.20, 0.10), (s * 1.05, 0.20, 0.10),
            (s * 0.80, 0.12, 1.05), atlas=atlas, tex="skin")
    # tail fan
    for i, dy in enumerate((-0.25, 0.0, 0.25)):
        fin(m, (dy * 0.6, 8.55, -3.30), (dy * 1.4, 8.20, -4.30),
            (dy * 2.0, 8.95, -4.10), atlas=atlas, tex="fin")
    return m


# ---------------------------------------------------------------- lizards
def build_eidechse(atlas):
    m = Mesh()
    ctrl = [(0, 3.70, -12.20), (0, 4.05, -8.40), (0, 4.25, -4.20),
            (0, 4.40, 0.00), (0, 4.35, 3.80), (0, 4.55, 6.60)]
    rk = [(0.00, (0.12, 0.12)), (0.16, (0.42, 0.38)), (0.34, (1.15, 0.95)),
          (0.52, (1.40, 1.12)), (0.72, (1.15, 0.95)), (0.88, (1.05, 0.90)),
          (1.00, (1.30, 1.05))]
    tube(m, ctrl, 30, lambda t: keyed(rk, t), sides=16, power=2.2,
         atlas=atlas, tex="skin", belly=0.92, u_per_tex=13.0)

    # head with jaw
    head = [(0, 4.60, 6.40), (0, 4.75, 7.60), (0, 4.75, 8.90), (0, 4.65, 9.90)]
    hrk = [(0.0, (1.35, 1.10)), (0.35, (1.30, 1.02)), (0.7, (0.95, 0.72)),
           (1.0, (0.55, 0.42))]
    tube(m, head, 12, lambda t: keyed(hrk, t), sides=14, power=2.6,
         atlas=atlas, tex="skin")
    jaw = [(0, 4.15, 6.70), (0, 4.05, 8.30), (0, 4.15, 9.60)]
    jrk = [(0.0, (1.10, 0.42)), (0.6, (0.78, 0.34)), (1.0, (0.46, 0.24))]
    tube(m, jaw, 8, lambda t: keyed(jrk, t), sides=10, power=2.4,
         atlas=atlas, tex="skin")
    for s in (-1, 1):
        disc(m, (s * 1.28, 5.05, 7.90), (s * 0.94, 0.2, 0.26), 0.34, 0.28,
             atlas=atlas, tex="eye", sides=10)
        limb(m, [(s * 1.28, 5.35, 7.30), (s * 1.40, 5.45, 8.05),
                 (s * 1.15, 5.35, 8.60)], [0.16, 0.13, 0.06], sides=6,
             atlas=atlas, tex="skin")
        # cheek frill
        fin(m, (s * 1.30, 4.90, 7.80), (s * 1.32, 4.45, 7.45),
            (s * 1.95, 4.30, 6.90), atlas=atlas, tex="fin")
        for i in range(5):
            t = i / 4.0
            blade(m, (s * 0.62, 4.10 + 0.04 * t, 7.40 + t * 1.9),
                  (s * 0.62, 3.72 + 0.04 * t, 7.45 + t * 1.9), 0.07,
                  atlas=atlas, tex="horn")
        disc(m, (s * 0.30, 4.62, 9.86), (s * 0.15, 0.25, 0.95), 0.08, 0.06,
             atlas=atlas, tex="slot", sides=6, dome=0.0)
        # legs
        limb(m, [(s * 1.10, 4.35, 3.60), (s * 2.20, 3.00, 4.30),
                 (s * 2.05, 0.95, 3.90)], [0.55, 0.40, 0.32], sides=9,
             atlas=atlas, tex="skin")
        limb(m, [(s * 2.05, 0.60, 3.90), (s * 2.05, 0.30, 4.75)],
             [0.30, 0.22], sides=8, atlas=atlas, tex="skin")
        for c in (-0.45, 0.0, 0.45):
            blade(m, (s * 2.05 + c, 0.30, 5.00),
                  (s * 2.05 + c * 1.35, 0.20, 5.60), 0.075,
                  atlas=atlas, tex="horn")
        limb(m, [(s * 1.20, 4.25, -3.20), (s * 2.35, 2.95, -2.30),
                 (s * 2.20, 0.95, -2.60)], [0.62, 0.46, 0.34], sides=9,
             atlas=atlas, tex="skin")
        limb(m, [(s * 2.20, 0.60, -2.60), (s * 2.20, 0.30, -1.75)],
             [0.32, 0.23], sides=8, atlas=atlas, tex="skin")
        for c in (-0.45, 0.0, 0.45):
            blade(m, (s * 2.20 + c, 0.30, -1.50),
                  (s * 2.20 + c * 1.35, 0.20, -0.90), 0.075,
                  atlas=atlas, tex="horn")

    # dorsal crest: blades from the neck to the tail
    for i in range(14):
        t = i / 13.0
        z = 6.0 - t * 16.5
        y = keyed([(0.0, 5.55), (0.4, 5.45), (0.75, 4.95), (1.0, 3.85)], t)
        h = 0.62 - 0.38 * t
        blade(m, (0, y, z + 0.25), (0, y + h, z - 0.15), 0.06,
              atlas=atlas, tex="fin")
    return m


ANIMALS = {
    "hai": (build_hai, BASE_RECTS),
    "schildkroete": (build_schildkroete, TURTLE_RECTS),
    "flamingo": (build_flamingo, BASE_RECTS),
    "eidechse": (build_eidechse, BASE_RECTS),
}

PAINTERS = {
    "hai": {"skin": paint_shark_skin, "fin": paint_fin, "horn": paint_beak,
            "eye": paint_eye, "slot": paint_slot},
    "schildkroete": {"shell": paint_shell, "skin": paint_lizard_skin,
                     "fin": paint_fin, "horn": paint_beak, "eye": paint_eye,
                     "slot": paint_slot},
    "flamingo": {"skin": paint_feathers, "fin": paint_flight_feathers,
                 "horn": paint_beak, "eye": paint_eye, "slot": paint_slot},
    "eidechse": {"skin": paint_lizard_skin, "fin": paint_fin,
                 "horn": paint_beak, "eye": paint_eye, "slot": paint_slot},
}


# ---------------------------------------------------------------- egg icons
EGGS = {
    "ei_hai": ((214, 224, 232), (86, 106, 120), (40, 52, 62)),
    "ei_schildkroete": ((222, 226, 186), (108, 132, 74), (62, 78, 40)),
    "ei_flamingo": ((248, 216, 214), (226, 128, 138), (150, 60, 70)),
    "ei_eidechse": ((228, 224, 198), (128, 134, 72), (60, 66, 34)),
}


def egg_icon(name, base, spot, dark):
    size = 16
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # egg silhouette
    d.ellipse((3, 1, 12, 14), fill=base + (255,))
    d.ellipse((4, 1, 11, 9), fill=base + (255,))
    # shading
    for i in range(4):
        a = 26 + i * 12
        d.arc((3 + i * 0.4, 1 + i * 0.5, 12 - i * 0.4, 14 - i * 0.3),
              200, 340, fill=dark + (a,))
    # speckles
    rng = random.Random(sum(base))
    for _ in range(9):
        x, y = rng.randint(4, 11), rng.randint(3, 12)
        d.point((x, y), fill=spot + (255,))
        if rng.random() < 0.5:
            d.point((x, y + 1), fill=dark + (200,))
    d.point((6, 4), fill=(255, 255, 255, 200))
    img.save(os.path.join(TEXTURES, "tierpark_%s.png" % name))
    return img


def main():
    os.makedirs(MODELS, exist_ok=True)
    os.makedirs(TEXTURES, exist_ok=True)
    for name, (builder, rects) in ANIMALS.items():
        atlas = Atlas(TEX, rects)
        model = builder(atlas)
        model.ground()
        model.write(os.path.join(MODELS, "tierpark_%s.obj" % name),
                    "tierpark %s" % name)
        pal = PALETTES[name]
        build_texture(atlas, pal, PAINTERS[name]).save(
            os.path.join(TEXTURES, "tierpark_%s.png" % name))
        x0, x1, y0, y1, z0, z1 = model.stats()
        print("%-13s %5d tris  %.2f x %.2f x %.2f nodes" % (
            name, len(model.tris), (x1 - x0) / 10.0, (y1 - y0) / 10.0,
            (z1 - z0) / 10.0))
    for name, (base, spot, dark) in EGGS.items():
        egg_icon(name, base, spot, dark)
    print("textures + egg icons written to", TEXTURES)


if __name__ == "__main__":
    main()
