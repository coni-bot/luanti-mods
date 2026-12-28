#!/usr/bin/env python3
"""Small modelling kit shared by the asset generators in this repo.

Lofts a superellipse cross-section along a Catmull-Rom spine, which is enough
to build organic creatures (bodies, necks, limbs, fins) out of quads. Luanti
convention: 10 units = 1 node, y = 0 is the feet, the model faces +Z, the OBJ
carries flat per-triangle normals (Luanti ignores vertex normals anyway).
"""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# ---------------------------------------------------------------- vectors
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
    """Smooth interpolation through [(t, scalar-or-tuple), ...]."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            f = smoothstep((t - t0) / (t1 - t0) if t1 > t0 else 0.0)
            if isinstance(v0, tuple):
                return tuple(a + (b - a) * f for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * f
    return keys[-1][1]


# ---------------------------------------------------------------- atlas
class Atlas:
    """Named rectangles inside one square texture, so UVs cannot bleed."""

    def __init__(self, size=256, rects=None, inset=0.8):
        self.size = size
        self.rects = dict(rects or {"skin": (0, 0, size - 1, size - 1)})
        self.inset = inset

    def uv(self, name, u, v, inset=None):
        x0, y0, x1, y1 = self.rects[name]
        i = self.inset if inset is None else inset
        px = x0 + i + u * (x1 - x0 - 2 * i)
        py = y0 + i + v * (y1 - y0 - 2 * i)
        return (px / self.size, 1.0 - py / self.size)

    def box(self, name):
        x0, y0, x1, y1 = self.rects[name]
        return (x0, y0, x1 - x0 + 1, y1 - y0 + 1)

    def blank(self):
        return Image.new("RGBA", (self.size, self.size), (0, 0, 0, 0))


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

    def ground(self):
        y0 = min(v[1] for v in self.verts)
        if abs(y0) > 1e-6:
            self.verts = [(x, y - y0, z) for (x, y, z) in self.verts]
            self._map = {}
            for i, (p, uv) in enumerate(zip(self.verts, self.uvs)):
                self._map[(round(p[0], 3), round(p[1], 3), round(p[2], 3),
                           round(uv[0], 5), round(uv[1], 5))] = i

    def merge(self, src, roll=0.0, pivot=(0.0, 0.0, 0.0)):
        """Append `src`, optionally rolled around the fore-aft (z) axis."""
        ca, sa = math.cos(roll), math.sin(roll)
        base = len(self.verts)
        for (x, y, z) in src.verts:
            dx, dy = x - pivot[0], y - pivot[1]
            self.verts.append((pivot[0] + dx * ca - dy * sa,
                               pivot[1] + dx * sa + dy * ca, z))
        self.uvs.extend(src.uvs)
        for a, b, c, n in src.tris:
            nx = n[0] * ca - n[1] * sa
            ny = n[0] * sa + n[1] * ca
            self.tris.append((a + base, b + base, c + base, (nx, ny, n[2])))

    def write(self, path, note=""):
        out = ["# %s - generated by tools/gen_*_assets.py" % note]
        out += ["v %.4f %.4f %.4f" % v for v in self.verts]
        out += ["vt %.6f %.6f" % uv for uv in self.uvs]
        for a, b, c, n in self.tris:
            out.append("vn %.4f %.4f %.4f" % n)
        for i, (a, b, c, n) in enumerate(self.tris):
            k = i + 1
            out.append("f %d/%d/%d %d/%d/%d %d/%d/%d" % (
                a + 1, a + 1, k, b + 1, b + 1, k, c + 1, c + 1, k))
        with open(path, "w") as fh:
            fh.write("\n".join(out) + "\n")


# ---------------------------------------------------------------- primitives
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


def tube(mesh, ctrl, n, radius, sides=14, power=2.0, atlas=None,
         tex="skin", tex_side=None, cap=True, belly=1.0, up_hint=(0, 1, 0),
         u_per_tex=16.0, u_offset=0.0, u_range=None):
    """Sweep a superellipse cross-section along `ctrl`.

    radius(t) -> (rx, ry). `belly` shrinks the lower half vertically. Ring
    angle 0 = dorsal, pi = belly, so texture v runs dorsal -> belly -> dorsal.
    u follows arclength (one texture width per `u_per_tex` units) so different
    body parts share one skin scale. `tex_side` paints the lower half with a
    different atlas cell (belly, shells, ...).
    """
    spine = catmull(ctrl, n)
    arclen = [0.0]
    for a, b in zip(spine, spine[1:]):
        arclen.append(arclen[-1] + vlen(vsub(b, a)))

    rings = []
    u_first = u_last = 0.0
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
        if i == 0:
            u_first = uu
        u_last = uu
        ring = []
        for j in range(sides):
            phi = math.tau * j / sides
            sx, sy = superellipse(phi, power)
            ry_eff = ry * (belly if sy < 0 else 1.0)
            p = vadd(c, vadd(vmul(side, rx * sx), vmul(up, ry_eff * sy)))
            cell = tex_side if (tex_side and sy < 0) else tex
            ring.append((p, atlas.uv(cell, uu, j / sides)))
        rings.append((c, ring))

    for (c0, r0), (c1, r1) in zip(rings, rings[1:]):
        for j in range(sides):
            k = (j + 1) % sides
            p0, uv0 = r0[j]
            p1, uv1 = r0[k]
            p2, uv2 = r1[k]
            p3, uv3 = r1[j]
            mid = vmul(vadd(vadd(p0, p1), vadd(p2, p3)), 0.25)
            mesh.quad(p0, p1, p2, p3, uv0, uv1, uv2, uv3,
                      outward=vsub(mid, vmul(vadd(c0, c1), 0.5)))

    if cap:
        for (c, ring), first in ((rings[0], True), (rings[-1], False)):
            center_uv = atlas.uv(tex, u_first if first else u_last, 0.5)
            for j in range(sides):
                k = (j + 1) % sides
                p0, uv0 = ring[j]
                p1, uv1 = ring[k]
                mesh.tri(c, p0, p1, center_uv, uv0, uv1,
                         outward=vsub(vadd(p0, p1), vmul(c, 2.0)))
    return rings


def limb(mesh, ctrl, radii, sides=10, power=2.0, atlas=None, tex="skin",
         n=None, belly=1.0, u_offset=0.0, u_range=None):
    n = n or max(6, len(ctrl) * 4)
    rkeys = [(i / (len(radii) - 1), r) for i, r in enumerate(radii)]

    def radius(t):
        r = keyed(rkeys, t)
        return (r, r * 1.06)
    return tube(mesh, ctrl, n, radius, sides=sides, power=power, atlas=atlas,
                tex=tex, belly=belly, u_offset=u_offset, u_range=u_range)


def fin(mesh, a, b, c, atlas=None, tex="membrane", uv=(0.1, 0.5, 0.9)):
    """Single-sheet triangle (rims, fins, spikes); Luanti renders it both sides."""
    uvs = [atlas.uv(tex, uv[0], 0.2), atlas.uv(tex, uv[0], 0.8),
           atlas.uv(tex, uv[2], 0.5)]
    mesh.tri(a, b, c, uvs[0], uvs[1], uvs[2])


def blade(mesh, base, tip, width, atlas=None, tex="horn", up=(0, 0, 1),
          sides=5):
    side = vnorm(vcross(up, vsub(tip, base)))
    if vlen(side) < 1e-6:
        side = (1.0, 0.0, 0.0)
    p0 = vadd(base, vmul(side, width))
    p1 = vsub(base, vmul(side, width))
    tube(mesh, [p0, tip], 2,
         lambda t: (0.02, width * (1 - t) ** 0.9 + 0.01),
         sides=sides, atlas=atlas, tex=tex, cap=False)


def disc(mesh, center, normal, rx, ry, atlas=None, tex="eye", sides=10,
         dome=0.05):
    side, up = frame(normal)
    ring = []
    for j in range(sides):
        phi = math.tau * j / sides
        p = vadd(center, vadd(vmul(side, rx * math.cos(phi)),
                             vmul(up, ry * math.sin(phi))))
        ring.append((p, atlas.uv(tex, 0.5 + 0.5 * math.cos(phi),
                                0.5 - 0.5 * math.sin(phi), inset=1.0)))
    tip = vadd(center, vmul(normal, dome))
    tip_uv = atlas.uv(tex, 0.5, 0.5, inset=1.0)
    for j in range(sides):
        k = (j + 1) % sides
        mesh.tri(tip, ring[j][0], ring[k][0], tip_uv, ring[j][1], ring[k][1],
                 outward=normal)


# ---------------------------------------------------------------- textures
def hx(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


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


def gradient(u, v, stops):
    """Sample colour stops [(t, rgb), ...] at v in 0..1."""
    c = stops[-1][1]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if v <= t1:
            c = mix(c0, c1, smoothstep((v - t0) / (t1 - t0)))
            break
    return c


def hide(size, stops, seed, grain=3.4, mottle=0.30, patches=22, folds=6,
         mirror=True):
    """Leathery/feathered base: gradient + mottling + grain + soft folds."""
    w, h = size
    rng = np.random.default_rng(seed)
    rows = np.zeros((h, w, 3), dtype=np.float32)
    for y in range(h):
        rows[y, :, :] = np.array(gradient(w, y / max(1, h - 1), stops),
                                 dtype=np.float32)
    broad = value_noise(w, h, 3, rng, 2)
    patchy = value_noise(w, h, 8, rng, 3)
    fine = value_noise(w, h, 26, rng, 2)
    shade = 1.0 + mottle * (broad - 0.5) + 0.20 * (patchy - 0.5) + 0.10 * (fine - 0.5)
    rows *= shade[:, :, None]
    rows += rng.normal(0.0, grain, size=(h, w, 1))

    img = Image.fromarray(np.clip(rows, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    blot = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blot)
    for _ in range(patches):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        rx, ry = rng.uniform(2.5, 10.0), rng.uniform(1.2, 4.0)
        a = int(rng.uniform(10, 32))
        bd.ellipse((cx - rx, cy - ry, cx + rx, cy + ry),
                   fill=((0, 0, 0, a) if rng.random() < 0.7 else (255, 240, 220, a // 2)))
    blot = blot.filter(ImageFilter.GaussianBlur(1.6))
    img = Image.alpha_composite(img, blot)

    if folds:
        creases = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(creases)
        for _ in range(folds):
            x0 = rng.integers(0, w)
            amp, phase = rng.uniform(1.0, 2.6), rng.uniform(0, math.tau)
            pts = [(x0 + math.sin(phase + y * 0.05) * amp, y) for y in range(0, h, 3)]
            tone = int(rng.uniform(8, 16))
            d.line(pts, fill=(0, 0, 0, tone), width=1)
            d.line([(x + 1.0, y) for x, y in pts],
                   fill=(255, 236, 220, int(tone * 0.45)), width=1)
        img = Image.alpha_composite(img, creases.filter(ImageFilter.GaussianBlur(0.8)))

    if mirror:
        # make v = 0 and v = 1 identical so the dorsal seam of a tube is invisible
        a = np.asarray(img.convert("RGB"), dtype=np.float32)
        for i in range(h // 2):
            a[h - 1 - i] = a[i]
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    return img


def stripe_bands(img, colour, count=7, jitter=2.4, alpha=70, along="u"):
    """Add soft darker bands (lizards, feathers) across the texture."""
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    step = (w if along == "u" else h) / count
    for i in range(count):
        x = i * step + step * 0.5
        if along == "u":
            d.line((x, 0, x + jitter, h), fill=colour + (alpha,), width=2)
        else:
            d.line((0, x, w, x + jitter), fill=colour + (alpha,), width=2)
    return Image.alpha_composite(img, layer.filter(ImageFilter.GaussianBlur(1.0)))
