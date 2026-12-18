#!/usr/bin/env python3
"""Organic dragon models + "skin" textures for the elementdrachen mod.

Replaces the old box-based generator: every body part is a lofted tube with a
superellipse cross-section swept along a Catmull-Rom spine, so torsos, necks,
tails and legs taper and bend instead of being stacked cuboids. Textures are
leathery hide (mottling, folds, grain), NOT scale rows; horn is keratin with
growth rings, wings are veined membrane.

UV contract (one 256x256 texture per dragon):
  skin      v = 0 dorsal (dark) -> v = 0.5 belly (light) -> v = 1 dorsal again,
            u = along the spine. The v gradient is mirrored so the dorsal seam
            has no visible discontinuity.
  membrane  u = root (wrist) -> tip, v = across the panel, veins run along u.
  horn      v = base (dark) -> tip (light), horizontal growth rings.
  eye       single cell: socket, iris, vertical slit pupil, highlight.

Run: python3 tools/gen_elementdrachen_skin.py
"""

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "elementdrachen")
MODELS = os.path.join(MOD, "models")
TEXTURES = os.path.join(MOD, "textures")

TEX = 256
RECTS = {
    #      x0   y0   x1   y1
    "skin":     (0, 0, 255, 191),
    "membrane": (0, 192, 127, 255),
    "horn":     (128, 192, 191, 255),
    "eye":      (192, 192, 239, 239),
}


# ---------------------------------------------------------------- math helpers
def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vmul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def vlen(a):
    return math.sqrt(vdot(a, a))


def vnorm(a):
    n = vlen(a) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def vlerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def catmull(ctrl, n):
    """Sample a Catmull-Rom spline through `ctrl` at n+1 points."""
    pts = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    out = []
    segs = len(ctrl) - 1
    for i in range(n + 1):
        t = i / n * segs
        k = min(int(t), segs - 1)
        f = t - k
        p0, p1, p2, p3 = pts[k], pts[k + 1], pts[k + 2], pts[k + 3]
        f2, f3 = f * f, f * f * f
        out.append(tuple(
            0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * f
                   + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * f2
                   + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * f3)
            for j in range(3)))
    return out


def keyed(keys, t):
    """Piecewise smooth interpolation through [(t, value), ...].

    Values may be scalars or tuples (e.g. an (rx, ry) radius pair).
    """
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            f = smoothstep((t - t0) / (t1 - t0) if t1 > t0 else 0.0)
            if isinstance(v0, tuple):
                return tuple(a + (b - a) * f for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * f
    return keys[-1][1]


def rect_uv(name, u, v, inset=0.8):
    x0, y0, x1, y1 = RECTS[name]
    px = x0 + inset + u * (x1 - x0 - 2 * inset)
    py = y0 + inset + v * (y1 - y0 - 2 * inset)
    return (px / TEX, 1.0 - py / TEX)


# ---------------------------------------------------------------- mesh
class Mesh:
    def __init__(self):
        self.verts = []
        self.uvs = []
        self.tris = []
        self._map = {}

    def _vert(self, p, uv):
        key = (round(p[0], 3), round(p[1], 3), round(p[2], 3),
               round(uv[0], 5), round(uv[1], 5))
        i = self._map.get(key)
        if i is None:
            i = len(self.verts)
            self._map[key] = i
            self.verts.append(p)
            self.uvs.append(uv)
        return i

    def tri(self, p0, p1, p2, uv0, uv1, uv2, outward=None):
        n = vcross(vsub(p1, p0), vsub(p2, p0))
        if vlen(n) < 1e-9:
            return
        n = vnorm(n)
        if outward is not None and vdot(n, outward) < 0.0:
            p1, p2 = p2, p1
            uv1, uv2 = uv2, uv1
            n = vmul(n, -1.0)
        a = self._vert(p0, uv0)
        b = self._vert(p1, uv1)
        c = self._vert(p2, uv2)
        self.tris.append((a, b, c, n))

    def quad(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3, outward=None):
        self.tri(p0, p1, p2, uv0, uv1, uv2, outward)
        self.tri(p0, p2, p3, uv0, uv2, uv3, outward)

    def stats(self):
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    def write(self, path, note=""):
        out = ["# %s - generated by tools/gen_elementdrachen_skin.py" % note]
        out += ["v %.4f %.4f %.4f" % v for v in self.verts]
        out += ["vt %.6f %.6f" % uv for uv in self.uvs]
        normals = []
        for a, b, c, n in self.tris:
            normals.append(len(normals) + 1)
            out.append("vn %.4f %.4f %.4f" % n)
        for (a, b, c, _), n in zip(self.tris, normals):
            out.append("f %d/%d/%d %d/%d/%d %d/%d/%d" % (
                a + 1, a + 1, n, b + 1, b + 1, n, c + 1, c + 1, n))
        with open(path, "w") as fh:
            fh.write("\n".join(out) + "\n")


# ---------------------------------------------------------------- tube lofting
def frame(tangent, up_hint=(0.0, 1.0, 0.0)):
    t = vnorm(tangent)
    if abs(vdot(t, up_hint)) > 0.94:
        up_hint = (0.0, 0.0, 1.0)
    side = vnorm(vcross(up_hint, t))
    up = vnorm(vcross(t, side))
    return side, up


def superellipse(phi, power):
    c, s = math.cos(phi), math.sin(phi)
    x = math.copysign(abs(s) ** (2.0 / power), s)
    y = math.copysign(abs(c) ** (2.0 / power), c)
    return x, y


def tube(mesh, ctrl, n, radius, sides=14, power=2.0, tex="skin",
         u_range=None, cap=True, belly=1.0, up_hint=(0, 1, 0),
         u_offset=0.0, u_per_tex=16.0):
    """Sweep a superellipse cross-section along `ctrl`.

    radius(t) -> (rx, ry); `belly` shrinks the lower half vertically.
    Ring angle 0 = dorsal, ring angle pi = belly, so texture v runs
    dorsal -> belly -> dorsal.

    u is derived from arclength (one texture width per `u_per_tex` world units)
    so a leg and a torso use the same skin scale instead of each stretching the
    whole atlas. `u_range` overrides that for flat parts.
    """
    spine = catmull(ctrl, n)
    arclen = [0.0]
    for a, b in zip(spine, spine[1:]):
        arclen.append(arclen[-1] + vlen(vsub(b, a)))
    total = arclen[-1] or 1.0

    rings = []
    for i, c in enumerate(spine):
        t = i / n
        if i == 0:
            tan = vsub(spine[1], spine[0])
        elif i == n:
            tan = vsub(spine[-1], spine[-2])
        else:
            tan = vsub(spine[i + 1], spine[i - 1])
        side, up = frame(tan, up_hint)
        rx, ry = radius(t)
        if u_range is not None:
            uu = u_range[0] + (u_range[1] - u_range[0]) * t
        else:
            uu = 0.015 + 0.97 * ((arclen[i] / u_per_tex + u_offset) % 1.0)
        ring = []
        for j in range(sides):
            phi = math.tau * j / sides
            sx, sy = superellipse(phi, power)
            ry_eff = ry * (belly if sy < 0 else 1.0)
            p = vadd(c, vadd(vmul(side, rx * sx), vmul(up, ry_eff * sy)))
            ring.append((p, rect_uv(tex, uu, j / sides)))
        if i == 0:
            u_first = uu
        u_last = uu
        rings.append((c, ring))

    for (c0, r0), (c1, r1) in zip(rings, rings[1:]):
        for j in range(sides):
            k = (j + 1) % sides
            p0, uv0 = r0[j]
            p1, uv1 = r0[k]
            p2, uv2 = r1[k]
            p3, uv3 = r1[j]
            mid = vmul(vadd(vadd(p0, p1), vadd(p2, p3)), 0.25)
            midc = vmul(vadd(c0, c1), 0.5)
            mesh.quad(p0, p1, p2, p3, uv0, uv1, uv2, uv3,
                      outward=vsub(mid, midc))

    if cap:
        for (c, ring), sign in ((rings[0], -1), (rings[-1], 1)):
            u = u_first if sign < 0 else u_last
            center_uv = rect_uv(tex, u, 0.5)
            cen = c
            for j in range(sides):
                k = (j + 1) % sides
                p0, uv0 = ring[j]
                p1, uv1 = ring[k]
                outward = vmul(vsub(vadd(p0, p1), vmul(cen, 2.0)), 1.0)
                mesh.tri(cen, p0, p1, center_uv, uv0, uv1, outward=outward)
    return rings


def fin(mesh, base_a, base_b, tip, tex="membrane", uv_scale=1.0):
    """Single-sheet membrane blade (Luanti renders it double-sided here)."""
    uv_a = rect_uv(tex, 0.1 * uv_scale, 0.15)
    uv_b = rect_uv(tex, 0.1 * uv_scale, 0.85)
    uv_t = rect_uv(tex, 0.95 * uv_scale, 0.5)
    mesh.tri(base_a, base_b, tip, uv_a, uv_b, uv_t)
    mesh.tri(base_b, base_a, tip, uv_b, uv_a, uv_t)


def blade(mesh, base, tip, width, tex="horn", up=(0, 0, 1)):
    """Thin tapered spike: a small 4-sided tube from base to tip."""
    side = vnorm(vcross(up, vsub(tip, base)))
    p0 = vadd(base, vmul(side, width))
    p1 = vsub(base, vmul(side, width))
    tube(mesh, [p0, tip], 2, lambda t: (0.02, width * (1 - t) ** 0.9 + 0.01),
         sides=5, tex=tex)


def limb(mesh, ctrl, radii, sides=10, power=2.0, tex="skin", n=None,
         u_range=None, u_offset=0.0):
    n = n or max(6, len(ctrl) * 4)
    rkeys = [(i / (len(radii) - 1), r) for i, r in enumerate(radii)]

    def radius(t):
        r = keyed(rkeys, t)
        return (r, r * 1.06)
    return tube(mesh, ctrl, n, radius, sides=sides, power=power, tex=tex,
                u_range=u_range, u_offset=u_offset)


def disc(mesh, center, normal, radius_x, radius_y, tex="eye", sides=10, dome=0.06):
    """Flat-ish eye plate facing `normal`."""
    side, up = frame(normal)
    ring = []
    for j in range(sides):
        phi = math.tau * j / sides
        p = vadd(center, vadd(vmul(side, radius_x * math.cos(phi)),
                             vmul(up, radius_y * math.sin(phi))))
        ring.append((p, rect_uv(tex, 0.5 + 0.5 * math.cos(phi),
                                0.5 - 0.5 * math.sin(phi), inset=1.0)))
    tip = vadd(center, vmul(normal, dome))
    tip_uv = rect_uv(tex, 0.5, 0.5, inset=1.0)
    for j in range(sides):
        k = (j + 1) % sides
        mesh.tri(tip, ring[j][0], ring[k][0], tip_uv, ring[j][1], ring[k][1],
                 outward=normal)


def merge_roll(dst, src, roll, pivot):
    """Append `src` into `dst`, rotating it around the fore-aft (z) axis at `pivot`.

    Used to give the wings a dihedral so their membrane stays visible from the
    front and side instead of collapsing to a line.
    """
    ca, sa = math.cos(roll), math.sin(roll)
    base = len(dst.verts)
    for (x, y, z) in src.verts:
        dx, dy = x - pivot[0], y - pivot[1]
        dst.verts.append((pivot[0] + dx * ca - dy * sa,
                          pivot[1] + dx * sa + dy * ca, z))
    dst.uvs.extend(src.uvs)
    for a, b, c, n in src.tris:
        nx = n[0] * ca - n[1] * sa
        ny = n[0] * sa + n[1] * ca
        dst.tris.append((a + base, b + base, c + base, (nx, ny, n[2])))


def wing(mesh, s, shoulder, elbow, wrist, tips, hip, sag=0.6, scallop=0.16,
         arm_r=0.5, finger_r=0.16, dihedral=15.0, rim=True):
    """One continuous bat wing.

    Leading edge = arm + outer finger, trailing edge = hip -> wingtip; the
    membrane between them is cambered and sags, with finger bones lying on top
    and a slim rim along the trailing edge. A single surface avoids the
    "stack of triangles" look of per-panel wings. `dihedral` (degrees) raises
    the wingtip so the membrane does not vanish edge-on.
    """
    pts = lambda p: (s * p[0], p[1], p[2])
    sh, el, wr, hp = pts(shoulder), pts(elbow), pts(wrist), pts(hip)
    tip_pts = [pts(t) for t in tips]
    outer = tip_pts[-1]
    m = Mesh()

    limb(m, [sh, el, wr], [arm_r * 1.2, arm_r, arm_r * 0.75], sides=9,
         tex="skin", n=12)

    nu, nw = 12, 8
    le = catmull([sh, el, wr, outer], nu)
    mid = vlerp(hp, outer, 0.45)
    mid = (mid[0], mid[1] - 0.5, mid[2] - 1.8)
    te = catmull([hp, mid, outer], nu)

    grid = []
    for i, (a, b) in enumerate(zip(le, te)):
        t = i / nu
        row = []
        for j in range(nw + 1):
            w = j / nw
            sc = 1.0 - scallop * math.sin(math.pi * w) * (t ** 3)
            p = vlerp(a, b, w * sc)
            # camber: the membrane bows down between leading and trailing edge
            p = (p[0], p[1] - sag * math.sin(math.pi * w) * (0.3 + 0.7 * t), p[2])
            row.append((p, rect_uv("membrane", t, w)))
        grid.append(row)

    for i in range(nu):
        for j in range(nw):
            p00, uv00 = grid[i][j]
            p10, uv10 = grid[i][j + 1]
            p11, uv11 = grid[i + 1][j + 1]
            p01, uv01 = grid[i + 1][j]
            m.quad(p00, p10, p11, p01, uv00, uv10, uv11, uv01)

    if rim:
        edge = [row[-1][0] for row in grid]
        tube(m, edge, len(edge) - 1, lambda t: (0.085, 0.085), sides=5,
             tex="membrane", cap=False)

    # finger bones on top of the membrane (slightly raised so they read)
    for tp in tip_pts[:-1]:
        up = (tp[0], tp[1] + 0.18, tp[2])
        limb(m, [vadd(wr, (0, 0.12, 0)), up], [finger_r, finger_r * 0.4],
             sides=6, tex="skin", n=8)
    # thumb claw at the wrist
    blade(m, vadd(wr, (0, 0.15, 0.15)), vadd(wr, (0.3, 0.6, 1.3)), 0.13,
          tex="horn")

    merge_roll(mesh, m, math.radians(dihedral) * s, (sh[0], sh[1], 0.0))
    return grid


def hx(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def clamp8(v):
    return max(0, min(255, int(round(v))))


def value_noise(w, h, cells, rng, octaves=3):
    out = np.zeros((h, w), dtype=np.float32)
    amp, total = 1.0, 0.0
    for _ in range(octaves):
        gw = max(2, int(cells))
        gh = max(2, int(cells * h / w))
        grid = rng.random((gh, gw)).astype(np.float32)
        img = Image.fromarray((grid * 255).astype(np.uint8)).resize(
            (w, h), Image.BICUBIC)
        out += amp * (np.asarray(img, dtype=np.float32) / 255.0)
        total += amp
        amp *= 0.55
        cells *= 2.1
    return out / total


def paint_skin(size, pal, seed):
    """Leathery hide: dorsal->flank->belly gradient, mottling, folds, grain.

    Horizontally tileable (u wraps on long bodies), vertically mirrored so the
    dorsal seam is invisible.
    """
    w, h = size
    rng = np.random.default_rng(seed)

    stops = [(0.00, pal["dorsal"]), (0.22, pal["flank_dark"]),
             (0.52, pal["flank"]), (0.78, pal["belly"]), (0.94, pal["belly_light"])]
    half = h // 2 + 1
    rows = np.zeros((half, w, 3), dtype=np.float32)
    for y in range(half):
        t = y / max(1, half - 1)
        c = stops[-1][1]
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                c = mix(c0, c1, smoothstep((t - t0) / (t1 - t0)))
                break
        rows[y, :, :] = np.array(c, dtype=np.float32)

    # broad hide patches (large blobs) + a finer leather grain
    broad = value_noise(w, half, 3, rng, octaves=2)
    patchy = value_noise(w, half, 8, rng, octaves=3)
    fine = value_noise(w, half, 26, rng, octaves=2)
    shade = 1.0 + 0.46 * (broad - 0.5) + 0.30 * (patchy - 0.5) + 0.13 * (fine - 0.5)
    rows *= shade[:, :, None]

    # hue drift so the hide is not a flat ramp
    tune = np.zeros((half, w, 3), dtype=np.float32)
    cool = value_noise(w, half, 6, rng, octaves=2) - 0.5
    warm = value_noise(w, half, 10, rng, octaves=2) - 0.5
    tune[:, :, 0] = warm * 20.0 + cool * 6.0
    tune[:, :, 1] = cool * 4.0 + warm * 3.0
    tune[:, :, 2] = cool * -16.0 + warm * 2.0
    rows += tune

    # per pixel grain
    rows += rng.normal(0.0, 4.5, size=(half, w, 1))

    # irregular dark blotches / old scars, drawn before the grain
    blot = Image.new("RGBA", (w, half), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blot)
    for _ in range(26):
        cx, cy = rng.uniform(0, w), rng.uniform(0, half)
        rx, ry = rng.uniform(2.5, 11.0), rng.uniform(1.2, 5.0)
        a = int(rng.uniform(10, 34))
        dark = rng.random() < 0.7
        col = (0, 0, 0, a) if dark else (255, 240, 220, a // 2)
        bd.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col)
    blot = blot.filter(ImageFilter.GaussianBlur(1.6))
    base_img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    base_img = Image.alpha_composite(base_img, blot)
    rows = np.asarray(base_img.convert("RGB"), dtype=np.float32)

    # mirror the half texture so the dorsal seam (v = 0 / v = 1) is continuous
    full = np.concatenate([rows, rows[::-1]], axis=0)[:h]
    img = Image.fromarray(np.clip(full, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # soft skin folds: gently wavy creases, mostly running around the body
    folds = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(folds)
    for _ in range(max(6, int(w / 26))):
        x0 = rng.integers(0, w)
        amp = rng.uniform(1.0, 2.4)
        phase = rng.uniform(0, math.tau)
        wob = rng.uniform(0.04, 0.07)
        pts = []
        for y in range(0, h, 3):
            x = x0 + math.sin(phase + y * wob) * amp + y * rng.uniform(-0.05, 0.05)
            pts.append((x, y))
        tone = int(rng.uniform(8, 16))
        d.line(pts, fill=(0, 0, 0, tone), width=1)
        off = [(x + 1.0, y) for x, y in pts]
        d.line(off, fill=(255, 236, 220, int(tone * 0.45)), width=1)
    folds = folds.filter(ImageFilter.GaussianBlur(0.8))
    img = Image.alpha_composite(img, folds)
    return img


def paint_membrane(size, pal, seed):
    w, h = size
    rng = np.random.default_rng(seed)
    rows = np.zeros((h, w, 3), dtype=np.float32)
    for x in range(w):
        t = x / max(1, w - 1)
        c = mix(pal["membrane_root"], pal["membrane"], t ** 0.7)
        rows[:, x, :] = np.array(c, dtype=np.float32)
    noise = value_noise(w, h, 6, rng, octaves=3)
    rows *= (0.9 + 0.2 * noise)[:, :, None]
    rows += rng.normal(0.0, 2.0, size=(h, w, 1))
    img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    vein = pal["membrane_vein"]

    # branching veins: one main strand per band, splitting and fading outward
    for v in np.linspace(0.1, 0.9, 6):
        y0 = v * h
        drift = rng.uniform(-0.16, 0.16)
        main = []
        for i in range(11):
            t = i / 10
            y = y0 + drift * h * t + math.sin(t * 3.1 + v * 5) * 2.2
            main.append((t * w, y))
        d.line(main, fill=vein + (86,), width=1)
        for k in range(2):
            t0 = rng.uniform(0.15, 0.6)
            idx = int(t0 * 10)
            bx, by = main[idx]
            bx2 = bx + w * rng.uniform(0.15, 0.3)
            by2 = by + rng.uniform(-9, 9)
            d.line([(bx, by), (bx + (bx2 - bx) * 0.5, by + (by2 - by) * 0.7), (bx2, by2)],
                   fill=vein + (48,), width=1)
    # faint capillaries
    for _ in range(26):
        x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
        d.line((x0, y0, x0 + rng.uniform(4, 14), y0 + rng.uniform(-4, 4)),
               fill=vein + (22,), width=1)
    # darker, thicker root edge (wrist side)
    d.line((0, 0, 0, h), fill=mix(pal["membrane_root"], (0, 0, 0), 0.25) + (150,), width=2)
    return img


def paint_horn(size, pal, seed):
    w, h = size
    rng = np.random.default_rng(seed)
    rows = np.zeros((h, w, 3), dtype=np.float32)
    for y in range(h):
        t = 1.0 - y / max(1, h - 1)
        c = mix(pal["horn"], pal["horn_tip"], t ** 0.8)
        rows[y, :, :] = np.array(c, dtype=np.float32)
    rows *= (0.94 + 0.12 * value_noise(w, h, 8, rng, 2))[:, :, None]
    img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    # keratin growth rings
    y = h
    while y > 0:
        y -= int(rng.integers(4, 7))
        d.line((0, y, w, y), fill=(0, 0, 0, 20), width=1)
        d.line((0, y + 1, w, y + 1), fill=(255, 255, 255, 14), width=1)
    d.line((0, h - 1, w, h - 1), fill=(0, 0, 0, 90), width=2)
    return img


def paint_eye(size, pal):
    w, h = size
    img = Image.new("RGBA", (w, h), (24, 18, 15, 255))
    d = ImageDraw.Draw(img)
    cx, cy = w / 2.0, h / 2.0
    rx, ry = w * 0.44, h * 0.42
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(10, 8, 7, 255))
    d.ellipse((cx - rx * 0.86, cy - ry * 0.86, cx + rx * 0.86, cy + ry * 0.86),
              fill=pal["iris"])
    for i in range(5):
        t = i / 4.0
        rr = rx * (0.8 - 0.7 * t)
        d.ellipse((cx - rr, cy - rr * 0.95, cx + rr, cy + rr * 0.95),
                  fill=mix(pal["iris"], pal["iris_glow"], 0.35 + 0.5 * t))
    # vertical slit pupil
    d.ellipse((cx - w * 0.09, cy - ry * 0.78, cx + w * 0.09, cy + ry * 0.78),
              fill=(12, 9, 8, 255))
    d.ellipse((cx - w * 0.11, cy - h * 0.1, cx + w * 0.11, cy + h * 0.1),
              fill=(12, 9, 8, 255))
    # wet highlight
    d.ellipse((cx - rx * 0.42, cy - ry * 0.55, cx - rx * 0.06, cy - ry * 0.2),
              fill=(255, 255, 255, 225))
    d.ellipse((cx - rx * 0.55, cy - ry * 0.7, cx + rx * 0.55, cy + ry * 0.7),
              outline=(0, 0, 0, 120), width=1)
    return img


def build_texture(pal):
    img = Image.new("RGBA", (TEX, TEX), (0, 0, 0, 0))

    def box(name):
        x0, y0, x1, y1 = RECTS[name]
        return (x0, y0, x1 - x0 + 1, y1 - y0 + 1)
    x, y, w, h = box("skin")
    img.paste(paint_skin((w, h), pal, pal["seed"]), (x, y))
    x, y, w, h = box("membrane")
    img.paste(paint_membrane((w, h), pal, pal["seed"] + 1), (x, y))
    x, y, w, h = box("horn")
    img.paste(paint_horn((w, h), pal, pal["seed"] + 2), (x, y))
    x, y, w, h = box("eye")
    img.paste(paint_eye((w, h), pal), (x, y))
    return img


# ---------------------------------------------------------------- palettes
PALETTES = {
    "feuer": dict(
        seed=7,
        dorsal=(70, 18, 16), flank_dark=(96, 26, 22), flank=(126, 38, 28),
        belly=(196, 116, 74), belly_light=(214, 146, 100),
        membrane=(126, 44, 30), membrane_root=(104, 40, 28),
        membrane_vein=(206, 104, 54),
        horn=(52, 46, 42), horn_tip=(206, 186, 166),
        iris=(238, 132, 34), iris_glow=(255, 206, 96),
    ),
    "wasser": dict(
        seed=11,
        dorsal=(14, 48, 66), flank_dark=(22, 74, 96), flank=(34, 104, 130),
        belly=(180, 224, 230), belly_light=(212, 240, 244),
        membrane=(88, 186, 206), membrane_root=(40, 104, 126),
        membrane_vein=(216, 244, 250),
        horn=(196, 220, 226), horn_tip=(255, 255, 255),
        iris=(112, 226, 250), iris_glow=(206, 250, 255),
    ),
    "erde": dict(
        seed=23,
        dorsal=(58, 48, 32), flank_dark=(86, 72, 46), flank=(112, 94, 60),
        belly=(160, 138, 102), belly_light=(184, 164, 128),
        membrane=(94, 116, 64), membrane_root=(76, 92, 54),
        membrane_vein=(156, 172, 104),
        horn=(190, 180, 154), horn_tip=(238, 232, 210),
        iris=(250, 186, 84), iris_glow=(255, 226, 160),
    ),
    "luft": dict(
        seed=31,
        dorsal=(158, 186, 202), flank_dark=(186, 210, 222), flank=(212, 230, 240),
        belly=(240, 248, 252), belly_light=(252, 255, 255),
        membrane=(196, 226, 240), membrane_root=(168, 198, 214),
        membrane_vein=(244, 252, 255),
        horn=(206, 224, 234), horn_tip=(255, 255, 255),
        iris=(86, 196, 255), iris_glow=(196, 240, 255),
    ),
}


# ---------------------------------------------------------------- dragons
def dragon_feuer():
    m = Mesh()
    # body: tail tip -> hips -> chest -> neck -> head base (one continuous spine)
    ctrl = [(0, 5.8, -20.0), (0, 6.6, -16.5), (0, 7.6, -12.0), (0, 8.6, -7.0),
            (0, 9.2, -2.0), (0, 9.6, 2.4), (0, 10.6, 5.4), (0, 12.2, 7.4),
            (0, 13.4, 8.9)]
    rk = [(0.00, (0.16, 0.16)), (0.12, (0.90, 0.84)), (0.30, (2.70, 2.35)),
          (0.46, (3.60, 3.10)), (0.60, (3.72, 3.24)), (0.72, (2.70, 2.50)),
          (0.85, (2.20, 2.10)), (1.00, (2.15, 2.05))]
    tube(m, ctrl, 40, lambda t: keyed(rk, t), sides=20, power=2.1, belly=0.92)

    head = [(0, 13.35, 8.6), (0, 13.6, 10.2), (0, 13.55, 11.9), (0, 13.4, 13.4)]
    hrk = [(0.0, (2.35, 2.10)), (0.35, (2.30, 2.05)), (0.7, (1.70, 1.45)),
            (1.0, (1.05, 0.92))]
    tube(m, head, 16, lambda t: keyed(hrk, t), sides=18, power=2.6)
    jaw = [(0, 12.55, 9.0), (0, 12.4, 11.2), (0, 12.45, 13.1)]
    jrk = [(0.0, (1.95, 0.95)), (0.55, (1.35, 0.72)), (1.0, (0.85, 0.52))]
    tube(m, jaw, 10, lambda t: keyed(jrk, t), sides=10, power=2.4)

    for s in (-1, 1):
        disc(m, (s * 2.1, 13.95, 11.4), (s * 0.94, 0.20, 0.28), 0.78, 0.62)
        limb(m, [(s * 2.1, 14.45, 10.8), (s * 2.25, 14.55, 11.7),
                 (s * 1.85, 14.4, 12.5)], [0.36, 0.28, 0.14], sides=6, tex="skin")
        limb(m, [(s * 1.05, 14.35, 10.0), (s * 1.75, 15.1, 8.6),
                 (s * 1.95, 15.5, 7.2)], [0.62, 0.32, 0.03], sides=7, tex="horn")
        limb(m, [(s * 1.5, 13.6, 9.4), (s * 2.1, 13.95, 8.3),
                 (s * 2.25, 14.05, 7.5)], [0.34, 0.18, 0.03], sides=6, tex="horn")
        fin(m, (s * 2.05, 13.4, 11.0), (s * 2.1, 12.9, 10.5),
            (s * 2.7, 12.7, 9.6), tex="membrane")
        for i in range(5):
            t = i / 4.0
            blade(m, (s * 1.05, 12.62 + 0.06 * t, 10.6 + t * 2.3),
                  (s * 1.05, 12.15 + 0.06 * t, 10.7 + t * 2.3), 0.13, tex="horn")
        disc(m, (s * 0.5, 13.4, 13.2), (s * 0.15, 0.25, 0.95), 0.20, 0.16,
             tex="horn", sides=6, dome=0.0)

    for s in (-1, 1):
        limb(m, [(s * 2.4, 9.6, 2.6), (s * 3.0, 6.9, 3.2),
                 (s * 2.85, 3.6, 2.9), (s * 2.9, 1.5, 3.1)],
             [1.35, 1.10, 0.88, 0.78], sides=12, tex="skin")
        limb(m, [(s * 2.9, 1.0, 3.1), (s * 2.9, 0.5, 4.4)],
             [0.82, 0.62], sides=8, tex="skin")
        for c in (-1.0, 0.0, 1.0):
            limb(m, [(s * 2.9 + c, 0.5, 4.9), (s * 2.9 + c * 1.5, 0.35, 5.7)],
                 [0.22, 0.03], sides=5, tex="horn")
        limb(m, [(s * 2.6, 8.8, -6.8), (s * 3.2, 5.2, -5.6),
                 (s * 2.95, 2.8, -4.8), (s * 2.95, 1.5, -4.4)],
             [1.75, 1.30, 0.95, 0.82], sides=12, tex="skin")
        limb(m, [(s * 2.95, 1.0, -4.4), (s * 2.95, 0.5, -3.1)],
             [0.85, 0.62], sides=8, tex="skin")
        for c in (-1.0, 0.0, 1.0):
            limb(m, [(s * 2.95 + c, 0.5, -2.6), (s * 2.95 + c * 1.5, 0.35, -1.8)],
                 [0.22, 0.03], sides=5, tex="horn")

    for s in (-1, 1):
        wing(m, s,
             shoulder=(2.2, 10.4, 2.4), elbow=(5.4, 12.0, -1.2),
             wrist=(8.4, 12.6, -0.2),
             tips=[(12.4, 13.2, -9.0), (16.6, 13.4, -4.6), (14.6, 13.8, 1.6)],
             hip=(2.8, 8.8, -6.8), sag=0.95, scallop=0.18, arm_r=0.85,
             finger_r=0.30, dihedral=11.0)

    for i in range(9):
        t = i / 8.0
        z = 4.6 - t * 13.5
        y = keyed([(0.0, 12.6), (0.35, 12.4), (0.7, 11.4), (1.0, 9.8)], t)
        h = 1.6 - 0.7 * t
        blade(m, (0, y, z + 0.45), (0, y + h, z - 0.2), 0.13, tex="membrane")
    fin(m, (0, 5.9, -19.0), (0, 5.6, -20.7), (0, 7.2, -21.4), tex="membrane")
    return m


def dragon_wasser():
    m = Mesh()
    ctrl = [(0, 5.6, -22.0), (0, 6.2, -18.0), (0, 6.8, -13.0), (0, 7.2, -8.0),
            (0, 7.4, -3.0), (0, 7.5, 2.0), (0, 8.0, 5.4), (0, 9.6, 8.2),
            (0, 11.4, 10.4)]
    rk = [(0.00, (0.14, 0.14)), (0.12, (0.62, 0.56)), (0.30, (1.55, 1.45)),
          (0.50, (2.15, 2.00)), (0.66, (2.30, 2.15)), (0.80, (1.95, 1.85)),
          (0.90, (1.70, 1.62)), (1.00, (1.75, 1.70))]
    tube(m, ctrl, 46, lambda t: keyed(rk, t), sides=20, power=2.0)

    head = [(0, 11.4, 10.0), (0, 11.6, 11.6), (0, 11.5, 13.3), (0, 11.3, 14.9)]
    hrk = [(0.0, (1.95, 1.80)), (0.3, (1.80, 1.55)), (0.7, (1.20, 1.00)),
           (1.0, (0.80, 0.65))]
    tube(m, head, 16, lambda t: keyed(hrk, t), sides=18, power=2.5)
    jaw = [(0, 10.7, 10.6), (0, 10.55, 12.8), (0, 10.6, 14.4)]
    jrk = [(0.0, (1.55, 0.72)), (0.6, (1.05, 0.58)), (1.0, (0.68, 0.42))]
    tube(m, jaw, 10, lambda t: keyed(jrk, t), sides=10, power=2.3)

    for s in (-1, 1):
        disc(m, (s * 1.85, 11.85, 12.5), (s * 0.95, 0.22, 0.2), 0.72, 0.60)
        limb(m, [(s * 1.85, 12.25, 11.9), (s * 1.95, 12.35, 12.7),
                 (s * 1.7, 12.25, 13.4)], [0.32, 0.26, 0.12], sides=6, tex="skin")
        limb(m, [(s * 1.1, 12.3, 11.6), (s * 1.8, 13.2, 10.4),
                 (s * 2.0, 13.6, 9.4)], [0.50, 0.26, 0.03], sides=7, tex="horn")
        fin(m, (s * 1.95, 11.8, 11.9), (s * 1.95, 11.2, 11.4),
            (s * 2.9, 11.0, 10.2), tex="membrane")
        fin(m, (s * 1.85, 11.5, 12.9), (s * 1.85, 11.0, 12.7),
            (s * 2.6, 10.8, 11.8), tex="membrane")
        for i in range(4):
            t = i / 3.0
            blade(m, (s * 0.9, 10.78 + 0.03 * t, 12.4 + t * 1.9),
                  (s * 0.9, 10.38 + 0.03 * t, 12.5 + t * 1.9), 0.11, tex="horn")
        disc(m, (s * 0.4, 11.35, 14.7), (s * 0.12, 0.3, 0.94), 0.17, 0.13,
             tex="horn", sides=6, dome=0.0)

        limb(m, [(s * 1.6, 7.6, 2.2), (s * 2.3, 4.8, 2.6),
                 (s * 2.2, 1.5, 2.5)], [0.95, 0.75, 0.60], sides=8, tex="skin")
        limb(m, [(s * 2.2, 1.0, 2.5), (s * 2.2, 0.5, 3.6)],
             [0.62, 0.45], sides=7, tex="skin")
        for c in (-0.6, 0.0, 0.6):
            limb(m, [(s * 2.2 + c, 0.5, 4.0), (s * 2.2 + c * 1.6, 0.35, 4.7)],
                 [0.16, 0.03], sides=5, tex="horn")
        limb(m, [(s * 1.7, 7.4, -6.6), (s * 2.4, 4.6, -5.6),
                 (s * 2.3, 1.5, -5.0)], [1.05, 0.82, 0.62], sides=8, tex="skin")
        limb(m, [(s * 2.3, 1.0, -5.0), (s * 2.3, 0.5, -3.9)],
             [0.65, 0.46], sides=7, tex="skin")
        for c in (-0.6, 0.0, 0.6):
            limb(m, [(s * 2.3 + c, 0.5, -3.5), (s * 2.3 + c * 1.6, 0.35, -2.8)],
                 [0.16, 0.03], sides=5, tex="horn")

        fin(m, (s * 1.9, 8.4, 1.6), (s * 2.0, 6.4, 0.6),
            (s * 5.2, 5.6, -2.6), tex="membrane")
        fin(m, (s * 2.0, 8.4, 3.0), (s * 2.6, 7.0, 3.4),
            (s * 5.4, 6.8, 2.6), tex="membrane")

    for i in range(18):
        t = i / 17.0
        z = 5.2 - t * 21.0
        y = keyed([(0.0, 9.0), (0.35, 8.6), (0.65, 8.4), (1.0, 7.0)], t)
        h = 2.4 - 1.5 * t
        blade(m, (0, y, z + 0.4), (0, y + h, z - 0.3), 0.14, tex="membrane")
    fin(m, (0, 5.8, -20.6), (0, 5.8, -23.2), (-4.0, 6.6, -24.0), tex="membrane")
    fin(m, (0, 5.8, -20.6), (0, 5.8, -23.2), (4.0, 6.6, -24.0), tex="membrane")
    return m


def dragon_erde():
    m = Mesh()
    ctrl = [(0, 4.8, -17.5), (0, 5.8, -14.0), (0, 6.8, -9.5), (0, 7.4, -4.5),
            (0, 7.8, 1.0), (0, 8.8, 5.0), (0, 10.2, 7.4), (0, 11.6, 9.0)]
    rk = [(0.00, (0.18, 0.18)), (0.14, (1.00, 0.90)), (0.32, (3.00, 2.70)),
          (0.50, (4.10, 3.70)), (0.62, (4.30, 3.85)), (0.75, (3.20, 2.95)),
          (0.88, (2.60, 2.40)), (1.00, (2.35, 2.20))]
    tube(m, ctrl, 34, lambda t: keyed(rk, t), sides=20, power=2.3, belly=0.90)

    head = [(0, 11.7, 8.8), (0, 12.1, 10.6), (0, 12.2, 12.5), (0, 12.1, 13.9)]
    hrk = [(0.0, (2.85, 2.55)), (0.35, (2.80, 2.45)), (0.7, (2.00, 1.70)),
           (1.0, (1.30, 1.10))]
    tube(m, head, 16, lambda t: keyed(hrk, t), sides=18, power=2.9)
    jaw = [(0, 11.0, 9.5), (0, 10.85, 11.8), (0, 10.95, 13.6)]
    jrk = [(0.0, (2.35, 1.05)), (0.55, (1.65, 0.85)), (1.0, (1.05, 0.62))]
    tube(m, jaw, 10, lambda t: keyed(jrk, t), sides=10, power=2.6)

    for s in (-1, 1):
        disc(m, (s * 2.6, 12.6, 11.8), (s * 0.95, 0.2, 0.24), 0.80, 0.66)
        limb(m, [(s * 2.6, 13.1, 11.1), (s * 2.75, 13.2, 12.0),
                 (s * 2.35, 13.1, 12.8)], [0.38, 0.30, 0.14], sides=6, tex="skin")
        limb(m, [(s * 1.5, 13.0, 10.6), (s * 2.4, 13.9, 9.5),
                 (s * 2.7, 14.3, 8.4)], [0.75, 0.42, 0.03], sides=7, tex="horn")
        limb(m, [(s * 2.4, 12.3, 9.9), (s * 3.3, 12.5, 9.0),
                 (s * 3.6, 12.5, 8.2)], [0.50, 0.26, 0.03], sides=6, tex="horn")
        fin(m, (s * 2.5, 12.0, 11.4), (s * 2.5, 11.4, 10.9),
            (s * 3.5, 11.2, 9.9), tex="membrane")
        for i in range(4):
            t = i / 3.0
            blade(m, (s * 1.3, 11.05 + 0.05 * t, 11.1 + t * 2.3),
                  (s * 1.3, 10.45 + 0.05 * t, 11.2 + t * 2.3), 0.16, tex="horn")
        disc(m, (s * 0.6, 12.2, 13.8), (s * 0.14, 0.28, 0.95), 0.22, 0.18,
             tex="horn", sides=6, dome=0.0)

        limb(m, [(s * 2.6, 8.4, 1.8), (s * 3.4, 4.9, 2.4),
                 (s * 3.3, 1.7, 2.4)], [1.65, 1.30, 1.05], sides=12, tex="skin")
        limb(m, [(s * 3.3, 1.1, 2.4), (s * 3.3, 0.5, 3.6)],
             [1.05, 0.82], sides=8, tex="skin")
        for c in (-1.1, 0.0, 1.1):
            limb(m, [(s * 3.3 + c, 0.5, 4.0), (s * 3.3 + c * 1.4, 0.32, 4.8)],
                 [0.26, 0.03], sides=5, tex="horn")
        limb(m, [(s * 2.7, 7.8, -6.2), (s * 3.5, 4.6, -5.4),
                 (s * 3.4, 1.7, -4.8)], [1.85, 1.45, 1.10], sides=12, tex="skin")
        limb(m, [(s * 3.4, 1.1, -4.8), (s * 3.4, 0.5, -3.6)],
             [1.10, 0.85], sides=8, tex="skin")
        for c in (-1.1, 0.0, 1.1):
            limb(m, [(s * 3.4 + c, 0.5, -3.2), (s * 3.4 + c * 1.4, 0.32, -2.4)],
                 [0.26, 0.03], sides=5, tex="horn")
        limb(m, [(s * 2.7, 9.4, 1.2), (s * 4.4, 10.0, -0.4),
                 (s * 5.0, 10.2, -1.4)], [0.85, 0.55, 0.22], sides=7, tex="skin")
        for i in range(3):
            blade(m, (s * 5.0, 10.2 + 0.15 * i, -1.4 - 0.15 * i),
                  (s * 5.6, 11.2 + 0.2 * i, -2.2 - 0.2 * i), 0.11, tex="horn")

    for i in range(6):
        t = i / 5.0
        z = 4.4 - t * 17.4
        y = keyed([(0.0, 9.6), (0.4, 9.8), (0.75, 8.8), (1.0, 7.0)], t)
        w = 1.8 - 0.8 * t
        limb(m, [(0, y - 0.3, z + w * 0.7), (0, y + 0.9, z),
                 (0, y - 0.3, z - w * 0.7)], [0.30, 0.62, 0.30],
             sides=6, tex="horn", n=6)

    limb(m, [(0, 5.8, -13.6), (0, 5.0, -16.0), (0, 4.8, -18.4),
             (0, 4.9, -20.4)], [1.15, 0.85, 1.05, 0.55], sides=9, tex="skin")
    for s in (-1, 1):
        blade(m, (s * 0.9, 5.4, -18.8), (s * 2.0, 6.2, -19.3), 0.16, tex="horn")
        blade(m, (s * 0.9, 4.2, -18.8), (s * 2.0, 3.4, -19.3), 0.16, tex="horn")
    blade(m, (0, 4.9, -19.9), (0, 4.2, -21.8), 0.20, tex="horn")
    return m


def dragon_luft():
    m = Mesh()
    ctrl = [(0, 6.6, -19.0), (0, 6.9, -15.0), (0, 7.2, -11.0), (0, 7.5, -6.5),
            (0, 7.9, -2.0), (0, 8.5, 2.6), (0, 9.8, 5.8), (0, 11.2, 8.0),
            (0, 12.3, 9.6)]
    rk = [(0.00, (0.12, 0.12)), (0.12, (0.55, 0.52)), (0.32, (1.25, 1.20)),
          (0.52, (1.70, 1.62)), (0.68, (1.65, 1.58)), (0.82, (1.40, 1.35)),
          (1.00, (1.40, 1.35))]
    tube(m, ctrl, 40, lambda t: keyed(rk, t), sides=20, power=2.0)

    head = [(0, 12.3, 9.4), (0, 12.5, 10.8), (0, 12.5, 12.2), (0, 12.4, 13.4)]
    hrk = [(0.0, (1.65, 1.50)), (0.3, (1.55, 1.40)), (0.7, (1.10, 0.92)),
           (1.0, (0.70, 0.58))]
    tube(m, head, 14, lambda t: keyed(hrk, t), sides=16, power=2.4)
    jaw = [(0, 11.7, 9.8), (0, 11.6, 11.4), (0, 11.7, 13.0)]
    jrk = [(0.0, (1.30, 0.60)), (0.6, (0.88, 0.48)), (1.0, (0.56, 0.36))]
    tube(m, jaw, 9, lambda t: keyed(jrk, t), sides=10, power=2.2)

    for s in (-1, 1):
        disc(m, (s * 1.5, 12.8, 11.2), (s * 0.95, 0.22, 0.2), 0.58, 0.50)
        limb(m, [(s * 1.5, 13.1, 10.7), (s * 1.6, 13.2, 11.4),
                 (s * 1.4, 13.1, 11.9)], [0.24, 0.20, 0.09], sides=6, tex="skin")
        limb(m, [(s * 0.85, 13.2, 10.4), (s * 1.5, 14.0, 9.2),
                 (s * 1.65, 14.4, 8.2)], [0.42, 0.22, 0.03], sides=7, tex="horn")
        fin(m, (s * 1.55, 12.4, 10.5), (s * 1.55, 11.8, 10.0),
            (s * 2.5, 11.6, 8.9), tex="membrane")
        for i in range(4):
            t = i / 3.0
            blade(m, (s * 0.8, 11.78 + 0.02 * t, 10.4 + t * 2.2),
                  (s * 0.8, 11.42 + 0.02 * t, 10.5 + t * 2.2), 0.10, tex="horn")
        disc(m, (s * 0.35, 12.4, 13.2), (s * 0.12, 0.3, 0.95), 0.15, 0.12,
             tex="horn", sides=6, dome=0.0)

        limb(m, [(s * 1.3, 8.1, 1.6), (s * 1.9, 5.2, 2.1),
                 (s * 1.85, 2.3, 2.1)], [0.80, 0.62, 0.50], sides=8, tex="skin")
        limb(m, [(s * 1.85, 1.6, 2.1), (s * 1.85, 0.5, 2.9)],
             [0.48, 0.35], sides=7, tex="skin")
        for c in (-0.55, 0.0, 0.55):
            limb(m, [(s * 1.85 + c, 0.5, 3.2), (s * 1.85 + c * 1.6, 0.32, 3.8)],
                 [0.13, 0.03], sides=5, tex="horn")
        limb(m, [(s * 1.4, 7.8, -6.4), (s * 2.0, 4.9, -5.6),
                 (s * 1.95, 2.3, -5.2)], [0.90, 0.68, 0.52], sides=8, tex="skin")
        limb(m, [(s * 1.95, 1.6, -5.2), (s * 1.95, 0.5, -4.4)],
             [0.50, 0.36], sides=7, tex="skin")
        for c in (-0.55, 0.0, 0.55):
            limb(m, [(s * 1.95 + c, 0.5, -4.1), (s * 1.95 + c * 1.6, 0.32, -3.5)],
                 [0.13, 0.03], sides=5, tex="horn")

        wing(m, s,
             shoulder=(1.5, 9.2, 1.4), elbow=(5.0, 10.6, -1.6),
             wrist=(9.0, 11.4, -0.6),
             tips=[(14.0, 12.2, -9.6), (19.0, 12.6, -5.0), (16.4, 13.0, 1.4)],
             hip=(1.8, 7.6, -6.6), sag=0.8, scallop=0.2, arm_r=0.62,
             finger_r=0.22, dihedral=13.0)

    for i in range(10):
        t = i / 9.0
        z = 4.0 - t * 15.0
        y = keyed([(0.0, 9.6), (0.4, 9.4), (0.75, 8.7), (1.0, 7.6)], t)
        h = 1.1 - 0.5 * t
        blade(m, (0, y, z + 0.3), (0, y + h, z - 0.2), 0.09, tex="membrane")
    fin(m, (0, 6.9, -18.2), (0, 6.9, -20.8), (-3.2, 7.8, -21.6), tex="membrane")
    fin(m, (0, 6.9, -18.2), (0, 6.9, -20.8), (3.2, 7.8, -21.6), tex="membrane")
    return m


DRAGONS = {
    "feuer": dragon_feuer,
    "wasser": dragon_wasser,
    "erde": dragon_erde,
    "luft": dragon_luft,
}


# ---------------------------------------------------------------- particles
def particle(path, inner, outer):
    size = 16
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = (size - 1) / 2.0
    for i in range(8, 0, -1):
        t = i / 7.0
        col = mix(inner, outer, t ** 1.4)
        alpha = int(255 * max(0.0, 1.0 - t) ** 0.9)
        d.ellipse((c - i, c - i, c + i, c + i), fill=col + (alpha,))
    img.save(path)


def ground(mesh):
    """Shift the model so the lowest point sits exactly on y = 0 (the entity origin)."""
    y0 = min(v[1] for v in mesh.verts)
    if abs(y0) > 1e-6:
        mesh.verts = [(x, y - y0, z) for (x, y, z) in mesh.verts]
        mesh._map = {}
        for i, (p, uv) in enumerate(zip(mesh.verts, mesh.uvs)):
            mesh._map[(round(p[0], 3), round(p[1], 3), round(p[2], 3),
                       round(uv[0], 5), round(uv[1], 5))] = i


def main():
    os.makedirs(MODELS, exist_ok=True)
    os.makedirs(TEXTURES, exist_ok=True)
    for name, factory in DRAGONS.items():
        model = factory()
        ground(model)
        obj = os.path.join(MODELS, "elementdrachen_%s.obj" % name)
        model.write(obj, "elementdrachen %s" % name)
        png = os.path.join(TEXTURES, "elementdrachen_%s.png" % name)
        build_texture(PALETTES[name]).save(png)
        x0, x1, y0, y1, z0, z1 = model.stats()
        print("%-7s %5d tris  %.2f x %.2f x %.2f nodes" % (
            name, len(model.tris), (x1 - x0) / 10.0, (y1 - y0) / 10.0,
            (z1 - z0) / 10.0))

    particles = {
        "fire": ((255, 236, 150), (214, 68, 12)),
        "water": ((214, 250, 255), (42, 132, 176)),
        "dust": ((196, 170, 122), (96, 76, 44)),
        "wind": ((255, 255, 255), (176, 214, 232)),
    }
    for name, (inner, outer) in particles.items():
        particle(os.path.join(TEXTURES, "elementdrachen_particle_%s.png" % name),
                 inner, outer)
    print("textures + particles written to", TEXTURES)


if __name__ == "__main__":
    main()
