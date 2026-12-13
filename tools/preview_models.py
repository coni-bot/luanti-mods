#!/usr/bin/env python3
"""Quick software preview of the dragon .obj models (no GPU, no Luanti client).

Renders four orthographic views per model with flat lighting and the real texture,
so the silhouette and UV layout can be checked before shipping.

Run: python3 tools/preview_models.py [outdir]
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "elementdrachen")

SS = 520  # size of a single view


def load_obj(path):
    v, vt, vn, tris = [], [], [], []
    for line in open(path):
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            v.append([float(x) for x in p[1:4]])
        elif p[0] == "vt":
            vt.append([float(x) for x in p[1:3]])
        elif p[0] == "vn":
            vn.append([float(x) for x in p[1:4]])
        elif p[0] == "f":
            idx = [tuple(int(i) - 1 for i in part.split("/")) for part in p[1:]]
            tris.append(idx)
    return np.array(v), np.array(vt), np.array(vn), tris


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def render(obj, tex, yaw, pitch, height=SS, width=SS):
    v, vt, vn, tris = obj
    R = rot_x(pitch) @ rot_y(yaw)
    pv = v @ R.T
    center = (pv.min(axis=0) + pv.max(axis=0)) / 2.0
    pv = pv - center
    extent = max(pv.max(axis=0) - pv.min(axis=0)) or 1.0
    scale = (min(height, width) * 0.82) / extent

    xs = pv[:, 0] * scale + width / 2.0
    ys = -pv[:, 1] * scale + height / 2.0
    zs = pv[:, 2]

    tw, th = tex.size
    tpx = np.asarray(tex, dtype=np.float32)
    buf = np.zeros((height, width, 3), dtype=np.float32)
    buf[:] = (26, 30, 38)
    zbuf = np.full((height, width), -1e9, dtype=np.float32)

    light = np.array([0.45, 0.75, 0.5])
    light /= np.linalg.norm(light)

    for idx in tris:
        (i0, t0, n0), (i1, t1, n1), (i2, t2, n2) = idx
        P = np.array([[xs[i0], ys[i0], zs[i0]],
                      [xs[i1], ys[i1], zs[i1]],
                      [xs[i2], ys[i2], zs[i2]]])
        T = np.array([vt[t0], vt[t1], vt[t2]])
        n = vn[n0] @ R.T
        n = n / (np.linalg.norm(n) or 1.0)
        shade = 0.42 + 0.58 * max(0.0, float(np.dot(n, light)))

        x_min, y_min = np.floor(P[:, :2].min(axis=0)).astype(int)
        x_max, y_max = np.ceil(P[:, :2].max(axis=0)).astype(int)
        x_min, y_min = max(0, x_min), max(0, y_min)
        x_max, y_max = min(width - 1, x_max), min(height - 1, y_max)
        if x_max < x_min or y_max < y_min:
            continue
        px = np.arange(x_min, x_max + 1)
        py = np.arange(y_min, y_max + 1)
        gx, gy = np.meshgrid(px + 0.5, py + 0.5)
        x0, y0 = P[0, 0], P[0, 1]
        x1, y1 = P[1, 0], P[1, 1]
        x2, y2 = P[2, 0], P[2, 1]
        det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(det) < 1e-9:
            continue
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / det
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / det
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not inside.any():
            continue
        depth = w0 * zs[i0] + w1 * zs[i1] + w2 * zs[i2]
        u = w0 * T[0, 0] + w1 * T[1, 0] + w2 * T[2, 0]
        vv = w0 * T[0, 1] + w1 * T[1, 1] + w2 * T[2, 1]
        # obj v axis points up -> image row goes down
        tx = np.clip((u * tw).astype(int), 0, tw - 1)
        ty = np.clip(((1.0 - vv) * th).astype(int), 0, th - 1)
        col = tpx[ty, tx, :3] * shade
        alpha = tpx[ty, tx, 3] / 255.0
        sub = zbuf[y_min:y_max + 1, x_min:x_max + 1]
        mask = inside & (depth > sub)
        if not mask.any():
            continue
        sub[mask] = depth[mask]
        reg = buf[y_min:y_max + 1, x_min:x_max + 1]
        reg[mask] = reg[mask] * (1 - alpha[mask][:, None]) + col[mask] * alpha[mask][:, None]

    img = Image.fromarray(np.clip(buf, 0, 255).astype(np.uint8))
    return img


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
    names = ["feuer", "wasser", "erde", "luft"]
    labels = {"feuer": "Feuerdrache", "wasser": "Wasserdrache",
              "erde": "Erdrache", "luft": "Luftdrache"}
    views = [("3/4 vorne", np.radians(-35), np.radians(14)),
             ("Seite", np.radians(-90), np.radians(4)),
             ("3/4 hinten", np.radians(145), np.radians(14)),
             ("vorne", np.radians(180), np.radians(6))]
    sheet = Image.new("RGB", (SS * 4, SS * len(names)), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    for row, name in enumerate(names):
        obj = load_obj(os.path.join(MOD, "models", "elementdrachen_%s.obj" % name))
        tex = Image.open(os.path.join(MOD, "textures",
                                      "elementdrachen_%s.png" % name)).convert("RGBA")
        for col, (label, yaw, pitch) in enumerate(views):
            img = render(obj, tex, yaw, pitch)
            sheet.paste(img, (col * SS, row * SS))
            draw.text((col * SS + 8, row * SS + 8), label, fill=(220, 220, 220))
        draw.text((0 * SS + SS - 120, row * SS + 8), labels[name], fill=(255, 220, 120))
    out = os.path.join(outdir, "dragon_preview.png")
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
