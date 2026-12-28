#!/usr/bin/env python3
"""Voxel-style models + 64x64 pixel-art textures for the `tierpark` mod.

Matches Mineclonia's own mobs: every animal is built from axis-aligned cuboids
(10 units = 1 node, faces +Z, y = 0 is the ground) and textured from a 64x64
atlas of 16x16 cells, flat-shaded, no smooth lofting.

  hai          — shark: snout/torso/tail boxes, thin fin boxes, gill boxes
  schildkroete — mini turtle: shell box with a rim, head, four stubby legs
  flamingo     — wader: body, stacked neck boxes, beak, thin legs, wing plates
  eidechse     — big lizard: torso/hips/head boxes, long tail boxes, crest

Run: python3 tools/gen_tiere_assets.py
Writes into tierpark/models and tierpark/textures.
"""

import os
import random

from PIL import Image, ImageDraw

import boxkit as bk
from boxkit import Atlas, Model

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "tierpark")
MODELS = os.path.join(MOD, "models")
TEXTURES = os.path.join(MOD, "textures")


# ---------------------------------------------------------------- cell art
def art_base(img, box, colour, rng, dark=None, light=None, speck=0, noise=8):
    x0, y0, w, h = box
    bk.fill(img, box, colour)
    if dark:
        bk.blocky_shade(img, box, dark, rng, blobs=5, w=4, h=2)
    if light:
        bk.blocky_shade(img, box, light, rng, blobs=3, w=3, h=2)
    if speck and dark:
        bk.speckle(img, box, dark, speck, rng)
    if noise:
        bk.noise_pixels(img, box, colour, noise, rng, prob=0.22)


def art_eye(img, box, iris, rng, slit=False):
    x0, y0, w, h = box
    bk.fill(img, box, (26, 22, 20))
    d = ImageDraw.Draw(img)
    d.rectangle((x0 + 2, y0 + 2, x0 + w - 3, y0 + h - 3), fill=tuple(iris) + (255,))
    if slit:
        d.rectangle((x0 + w // 2 - 1, y0 + 3, x0 + w // 2, y0 + h - 4),
                    fill=(12, 10, 9, 255))
    else:
        d.rectangle((x0 + w // 2 - 2, y0 + h // 2 - 2,
                     x0 + w // 2 + 1, y0 + h // 2 + 1), fill=(12, 10, 9, 255))
    d.rectangle((x0 + 3, y0 + 3, x0 + 4, y0 + 4), fill=(255, 255, 255, 235))


def art_shell(img, box, base, light, seam, rng):
    x0, y0, w, h = box
    bk.fill(img, box, seam)
    d = ImageDraw.Draw(img)
    for r in range(3):
        for c in range(3):
            px, py = x0 + c * 5, y0 + r * 5
            tone = light if (r + c) % 2 else base
            tone = bk.mix(tone, light, rng.uniform(0.0, 0.3))
            d.rectangle((px + 1, py + 1, px + 5, py + 5), fill=tuple(tone) + (255,))
            d.rectangle((px + 2, py + 2, px + 4, py + 4),
                        fill=bk.shade(tone, 1.06) + (255,))
            d.point((px + 3, py + 3), fill=bk.shade(tone, 0.88) + (255,))
    bk.noise_pixels(img, box, base, 6, rng, prob=0.12)


def art_bands(img, box, colour, rng, every=4):
    x0, y0, w, h = box
    d = ImageDraw.Draw(img)
    for x in range(x0, x0 + w, every):
        d.line((x, y0, x, y0 + h - 1), fill=tuple(colour) + (150,))
    bk.noise_pixels(img, box, colour, 5, rng, prob=0.15)


def art_feathers(img, box, base, streak, rng):
    x0, y0, w, h = box
    bk.fill(img, box, base)
    d = ImageDraw.Draw(img)
    for x in range(x0 + 1, x0 + w, 2):
        y_end = y0 + h - 1 - rng.randint(0, 3)
        d.line((x, y0 + 1, x, y_end), fill=tuple(streak) + (110,))
    for _ in range(6):
        bx = x0 + rng.randint(0, w - 2)
        by = y0 + rng.randint(0, h - 2)
        d.point((bx, by), fill=bk.shade(base, 1.15) + (255,))


def art_beak(img, box, base, tip, rng):
    x0, y0, w, h = box
    bk.fill(img, box, base)
    d = ImageDraw.Draw(img)
    d.rectangle((x0, y0, x0 + w // 2, y0 + h - 1), fill=bk.mix(base, tip, 0.45) + (255,))
    d.rectangle((x0 + w - 5, y0, x0 + w - 1, y0 + h - 1), fill=tuple(tip) + (255,))
    d.line((x0, y0 + h // 2, x0 + w - 1, y0 + h // 2), fill=bk.shade(base, 0.7) + (140,))


def art_flat(img, box, colour, rng, noise=5):
    bk.fill(img, box, colour)
    bk.noise_pixels(img, box, colour, noise, rng, prob=0.2)


# ---------------------------------------------------------------- textures
def texture_specs(name, pal):
    """cell name -> painter"""
    rng = random.Random(pal["seed"])
    if name == "hai":
        return {
            "main": lambda i, b: art_base(i, b, pal["main"], rng, pal["main2"],
                                          pal["light"], speck=6),
            "main2": lambda i, b: art_base(i, b, pal["main2"], rng, None,
                                           pal["main"], noise=5),
            "belly": lambda i, b: art_flat(i, b, pal["belly"], rng, 4),
            "fin": lambda i, b: art_base(i, b, pal["fin"], rng, pal["fin_tip"],
                                         None, noise=4),
            "horn": lambda i, b: art_flat(i, b, pal["teeth"], rng, 3),
            "slot": lambda i, b: art_flat(i, b, pal["slot"], rng, 4),
            "eye": lambda i, b: art_eye(i, b, pal["iris"], rng, slit=True),
        }
    if name == "schildkroete":
        return {
            "main": lambda i, b: art_base(i, b, pal["main"], rng, pal["main2"],
                                          pal["light"], speck=5),
            "main2": lambda i, b: art_base(i, b, pal["main2"], rng, None, None, noise=4),
            "belly": lambda i, b: art_flat(i, b, pal["belly"], rng, 4),
            "shell": lambda i, b: art_shell(i, b, pal["shell"], pal["shell_light"],
                                            pal["shell_seam"], rng),
            "shell2": lambda i, b: art_bands(i, b, pal["shell_seam"], rng, every=3),
            "claw": lambda i, b: art_flat(i, b, pal["claw"], rng, 3),
            "eye": lambda i, b: art_eye(i, b, pal["iris"], rng),
        }
    if name == "flamingo":
        return {
            "main": lambda i, b: art_feathers(i, b, pal["main"], pal["main2"], rng),
            "main2": lambda i, b: art_flat(i, b, pal["main2"], rng, 4),
            "belly": lambda i, b: art_feathers(i, b, pal["belly"], pal["main"], rng),
            "wing": lambda i, b: art_base(i, b, pal["wing"], rng, pal["wing_dark"],
                                          None, noise=4),
            "beak": lambda i, b: art_beak(i, b, pal["beak"], pal["beak_tip"], rng),
            "horn": lambda i, b: art_flat(i, b, pal["legs"], rng, 3),
            "slot": lambda i, b: art_flat(i, b, pal["slot"], rng, 3),
            "eye": lambda i, b: art_eye(i, b, pal["iris"], rng),
        }
    return {  # eidechse
        "main": lambda i, b: art_base(i, b, pal["main"], rng, pal["main2"],
                                      pal["light"], speck=7),
        "main2": lambda i, b: art_base(i, b, pal["main2"], rng, None, None, noise=5),
        "belly": lambda i, b: art_flat(i, b, pal["belly"], rng, 4),
        "fin": lambda i, b: art_bands(i, b, pal["crest"], rng, every=4),
        "claw": lambda i, b: art_flat(i, b, pal["claw"], rng, 3),
        "horn": lambda i, b: art_flat(i, b, pal["claw"], rng, 3),
        "slot": lambda i, b: art_flat(i, b, pal["slot"], rng, 4),
        "eye": lambda i, b: art_eye(i, b, pal["iris"], rng, slit=True),
    }


def build_texture(atlas, name, pal):
    img = atlas.blank_tex()
    for cell, painter in texture_specs(name, pal).items():
        painter(img, atlas.box(cell))
    return img


# ---------------------------------------------------------------- palettes
PALETTES = {
    "hai": dict(seed=5, main=(92, 112, 126), main2=(66, 84, 98),
                light=(120, 140, 152), belly=(226, 232, 236),
                fin=(84, 102, 116), fin_tip=(46, 58, 68),
                teeth=(238, 240, 242), slot=(22, 20, 22),
                iris=(24, 26, 30)),
    "schildkroete": dict(seed=13, main=(84, 116, 62), main2=(62, 90, 46),
                         light=(112, 146, 82), belly=(214, 208, 158),
                         shell=(126, 96, 52), shell_light=(168, 136, 74),
                         shell_seam=(70, 52, 28), claw=(226, 220, 190),
                         iris=(240, 200, 96)),
    "flamingo": dict(seed=27, main=(238, 154, 160), main2=(212, 118, 128),
                     belly=(250, 196, 194), wing=(58, 52, 58),
                     wing_dark=(34, 30, 36), beak=(246, 208, 196),
                     beak_tip=(34, 30, 32), legs=(238, 168, 168),
                     slot=(24, 20, 22), iris=(252, 232, 158)),
    "eidechse": dict(seed=41, main=(112, 124, 62), main2=(80, 92, 44),
                     light=(150, 158, 88), belly=(212, 204, 156),
                     crest=(172, 132, 52), claw=(226, 220, 196),
                     slot=(20, 18, 16), iris=(240, 172, 64)),
}


# ---------------------------------------------------------------- models
def build_hai(atlas):
    m = Model("tierpark hai", atlas)
    # snout -> torso -> rear -> tail, chunky blocks like the game's fish
    m.box(0, 7.4, 11.0, 9.6, 5.2, 5.6, "main", {"top": "main", "bottom": "belly"})
    m.box(0, 8.0, 5.6, 12.4, 7.4, 7.0, "main", {"top": "main", "bottom": "belly"})
    m.box(0, 8.1, -1.2, 11.4, 7.0, 6.6, "main", {"top": "main", "bottom": "belly"})
    m.box(0, 7.6, -6.6, 8.0, 5.0, 5.2, "main", {"bottom": "belly"})
    m.box(0, 7.2, -9.8, 5.0, 3.4, 3.4, "main", {"bottom": "belly"})
    # fins (thin boxes)
    m.box(0, 11.4, 0.8, 3.0, 4.0, 6.2, "fin")
    m.box(0, 13.4, 0.0, 2.2, 2.0, 4.4, "fin")
    m.box(0, 10.0, -5.8, 2.4, 2.6, 3.6, "fin")
    m.box(0, 9.9, -11.6, 2.6, 4.6, 3.4, "fin")
    m.box(0, 12.6, -12.4, 2.2, 2.4, 2.2, "fin")
    m.box(0, 5.4, -11.5, 2.6, 3.6, 3.0, "fin")
    m.box(0, 3.2, -12.0, 2.2, 1.8, 2.0, "fin")
    for s in (-1, 1):
        m.box(s * 6.2, 6.9, 3.0, 5.0, 1.5, 4.8, "fin")
        m.box(s * 3.5, 5.6, -4.2, 2.8, 1.2, 2.6, "fin")
        m.box(s * 6.3, 8.8, 8.6, 0.6, 1.8, 1.8, "eye")
        for z in (3.4, 2.2, 1.0):
            m.box(s * 6.06, 8.0, z, 0.4, 2.6, 0.7, "slot")
    # mouth line + teeth row
    m.box(0, 6.6, 9.8, 8.2, 0.8, 5.0, "slot")
    m.box(0, 7.15, 9.9, 7.6, 0.5, 4.4, "horn")
    m.box(0, 7.5, 13.6, 5.6, 1.6, 0.6, "main2")
    return m


def build_schildkroete(atlas):
    m = Model("tierpark schildkroete", atlas)
    # carapace + rim, then the animal underneath
    m.box(0, 2.3, 0, 5.6, 2.6, 6.6, "shell", {"bottom": "belly"})
    m.box(0, 1.3, 0, 6.4, 1.0, 7.4, "shell2")
    m.box(0, 1.2, 0.2, 5.4, 1.3, 6.6, "main")
    m.box(0, 2.0, 5.1, 2.6, 2.2, 2.6, "main", {"bottom": "belly"})
    m.box(0, 1.8, 3.4, 1.8, 1.8, 2.2, "main")
    for s in (-1, 1):
        m.box(s * 2.4, 1.1, 2.4, 1.7, 2.0, 1.9, "main")
        m.box(s * 2.7, 0.45, 3.5, 1.9, 0.9, 2.1, "main2")
        m.box(s * 3.1, 0.35, 4.2, 0.7, 0.7, 0.9, "claw")
        m.box(s * 2.4, 1.1, -2.3, 1.7, 2.0, 1.9, "main")
        m.box(s * 2.7, 0.45, -3.4, 1.9, 0.9, 2.1, "main2")
        m.box(s * 3.1, 0.35, -4.1, 0.7, 0.7, 0.9, "claw")
        m.box(s * 1.36, 2.35, 5.95, 0.4, 0.9, 0.9, "eye")
    m.box(0, 1.3, -4.0, 1.0, 1.0, 1.5, "main")
    m.box(0, 1.95, 6.3, 1.6, 0.6, 0.6, "slot")
    return m


def build_flamingo(atlas):
    m = Model("tierpark flamingo", atlas)
    m.box(0, 9.2, 0, 5.2, 4.8, 8.6, "main", {"bottom": "belly"})
    m.box(0, 8.6, 3.8, 4.4, 4.0, 3.0, "main", {"bottom": "belly"})
    m.box(0, 11.7, 2.9, 2.2, 3.0, 2.2, "main")
    m.box(0, 13.4, 2.1, 2.0, 2.6, 2.0, "main")
    m.box(0, 14.7, 2.6, 2.6, 2.4, 3.0, "main")
    m.box(0, 14.3, 4.5, 1.6, 1.4, 3.2, "beak")
    m.box(0, 13.9, 6.1, 1.4, 1.2, 1.0, "slot")
    m.box(0, 13.4, 6.7, 1.3, 0.9, 0.8, "slot")
    for s in (-1, 1):
        m.box(s * 1.3, 4.8, 0.2, 1.2, 8.8, 1.2, "horn")
        m.box(s * 1.3, 0.35, 0.9, 1.8, 0.7, 2.6, "horn")
        m.box(s * 2.7, 9.8, -1.0, 0.9, 2.4, 4.4, "main",
              {"bottom": "wing", "back": "wing", "right": "wing", "left": "wing"})
        m.box(s * 1.4, 15.2, 3.6, 0.4, 0.9, 0.9, "eye")
    m.box(0, 9.4, -4.5, 2.6, 1.8, 1.4, "wing")
    return m


def build_eidechse(atlas):
    m = Model("tierpark eidechse", atlas)
    m.box(0, 4.4, 0, 5.2, 3.8, 9.0, "main", {"bottom": "belly"})
    m.box(0, 4.6, 5.2, 4.6, 3.4, 4.4, "main", {"bottom": "belly"})
    m.box(0, 4.2, -4.6, 4.8, 3.6, 4.6, "main", {"bottom": "belly"})
    m.box(0, 4.9, 8.4, 3.8, 3.0, 4.4, "main", {"top": "main2", "bottom": "belly"})
    m.box(0, 4.6, 11.1, 2.8, 2.2, 2.4, "main", {"bottom": "belly"})
    m.box(0, 3.9, 10.4, 2.6, 0.9, 3.6, "main2")
    # tail, tapering cubes
    for z, sx, sy in ((-8.2, 4.0, 3.0), (-11.4, 3.0, 2.4), (-14.4, 2.0, 1.6),
                      (-17.0, 1.2, 1.0)):
        m.box(0, 4.1 - (0.2 if z < -12 else 0.0), z, sx, sy, 3.2, "main",
              {"bottom": "belly"})
    for s in (-1, 1):
        m.box(s * 2.9, 3.2, 3.8, 1.8, 3.2, 2.4, "main")
        m.box(s * 3.7, 1.0, 4.0, 1.4, 2.2, 1.8, "main2")
        m.box(s * 3.7, 0.35, 5.0, 1.8, 0.7, 2.6, "main2")
        for c in (-0.5, 0.0, 0.5):
            m.box(s * 3.7 + c, 0.3, 6.4, 0.5, 0.6, 0.8, "claw")
        m.box(s * 3.0, 3.0, -3.8, 2.0, 3.0, 2.6, "main")
        m.box(s * 3.8, 1.0, -3.6, 1.5, 2.2, 1.9, "main2")
        m.box(s * 3.8, 0.35, -2.6, 1.8, 0.7, 2.4, "main2")
        for c in (-0.5, 0.0, 0.5):
            m.box(s * 3.8 + c, 0.3, -1.2, 0.5, 0.6, 0.8, "claw")
        m.box(s * 1.96, 5.4, 8.6, 0.4, 1.0, 1.0, "eye")
        m.box(s * 0.9, 5.9, 9.6, 0.5, 0.5, 0.8, "slot")
        # head crest
        m.box(s * 1.1, 6.6, 8.0, 0.6, 1.2, 2.6, "fin")
    # dorsal crest boxes
    for z, h in ((3.4, 1.3), (1.2, 1.5), (-1.0, 1.5), (-3.4, 1.2),
                 (-5.8, 1.0), (-8.0, 0.8)):
        m.box(0, 6.3 + h / 2 - 0.4, z, 0.8, h, 2.0, "fin")
    return m


ANIMALS = {
    "hai": build_hai,
    "schildkroete": build_schildkroete,
    "flamingo": build_flamingo,
    "eidechse": build_eidechse,
}


# ---------------------------------------------------------------- egg icons
EGGS = {
    "ei_hai": ((214, 224, 232), (86, 106, 120), (40, 52, 62)),
    "ei_schildkroete": ((222, 226, 186), (108, 132, 74), (62, 78, 40)),
    "ei_flamingo": ((248, 216, 214), (226, 128, 138), (150, 60, 70)),
    "ei_eidechse": ((228, 224, 198), (128, 134, 72), (60, 66, 34)),
}


def egg_icon(name, base, spot, dark):
    """Chunky 16x16 pixel-art egg, like the game's own item icons."""
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = random.Random(sum(base) + len(name))
    shape = [
        "....####........",
        "..########......",
        ".##########.....",
        ".##########.....",
        "############....",
        "############....",
        "############....",
        "############....",
        ".##########.....",
        ".##########.....",
        "..########......",
        "...######.......",
    ]
    ox, oy = 2, 2
    for y, row in enumerate(shape):
        for x, ch in enumerate(row):
            if ch == "#":
                shade = base
                if x < 4 or y > 9:
                    shade = bk.mix(base, dark, 0.22)
                d.point((ox + x, oy + y), fill=tuple(shade) + (255,))
    for _ in range(8):
        x = rng.randint(ox + 3, ox + 10)
        y = rng.randint(oy + 2, oy + 9)
        d.point((x, y), fill=tuple(spot) + (255,))
    d.point((ox + 4, oy + 2), fill=(255, 255, 255, 230))
    d.point((ox + 5, oy + 2), fill=(255, 255, 255, 160))
    img.save(os.path.join(TEXTURES, "tierpark_%s.png" % name))
    return img


def main():
    os.makedirs(MODELS, exist_ok=True)
    os.makedirs(TEXTURES, exist_ok=True)
    for name, builder in ANIMALS.items():
        atlas = Atlas()
        model = builder(atlas)
        model.ground()
        model.write(os.path.join(MODELS, "tierpark_%s.obj" % name),
                    "tierpark %s" % name)
        build_texture(atlas, name, PALETTES[name]).save(
            os.path.join(TEXTURES, "tierpark_%s.png" % name))
        x0, x1, y0, y1, z0, z1 = model.stats()
        print("%-13s %4d boxes  %d tris  %.2f x %.2f x %.2f nodes" % (
            name, len(model.quads) // 6, len(model.quads) * 2,
            (x1 - x0) / 10.0, (y1 - y0) / 10.0, (z1 - z0) / 10.0))
    for name, (base, spot, dark) in EGGS.items():
        egg_icon(name, base, spot, dark)
    print("textures + egg icons written to", TEXTURES)


if __name__ == "__main__":
    main()
