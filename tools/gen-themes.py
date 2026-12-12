#!/usr/bin/env python3
"""LUNA themes: Material 3 palettes (matugen) + painted day/night scenes.

Scenes are ported from the AOS launcher styles (portrait 1080x2400) and
re-laid out for 16:9 desktops.  Usage:

    gen-themes.py OUT_DIR [theme ...]

Writes, per theme:
    OUT_DIR/themes/<id>.palette        shell vars: NAME, day_*, night_*
    OUT_DIR/themes/<id>.png            picker preview (day | night)
    OUT_DIR/backgrounds/<id>-day.jpg
    OUT_DIR/backgrounds/<id>-night.jpg
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 2560, 1440
SS = 2  # supersampling for shape edges
FONT_DIR = Path("/usr/share/fonts/ttf-nunito")


# ───────────────────────── colour helpers ─────────────────────────
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, stops):
        """stops: [(pos, '#hex'), ...] vertical gradient."""
        ys = np.linspace(0, 1, H)
        col = np.zeros((H, 3), np.float32)
        pos = [p for p, _ in stops]
        cs = [rgb(c) for _, c in stops]
        for ch in range(3):
            col[:, ch] = np.interp(ys, pos, [c[ch] for c in cs])
        self.img = Image.fromarray(np.repeat(col[:, None, :], W, 1).astype(np.uint8)).convert("RGBA")
        self.rng = np.random.default_rng(7)

    # -- shapes, drawn on a 2x mask and composited with alpha --
    def _mask(self):
        m = Image.new("L", (W * SS, H * SS), 0)
        return m, ImageDraw.Draw(m)

    def _put(self, m, color, alpha=255):
        m = m.resize((W, H), Image.LANCZOS)
        if alpha != 255:
            m = m.point(lambda v: v * alpha // 255)
        layer = Image.new("RGBA", (W, H), rgb(color) + (0,))
        layer.putalpha(m)
        self.img.alpha_composite(layer)

    def poly(self, pts, color, alpha=255):
        m, d = self._mask()
        d.polygon([(x * SS, y * SS) for x, y in pts], fill=255)
        self._put(m, color, alpha)

    def circle(self, x, y, r, color, alpha=255):
        m, d = self._mask()
        d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=255)
        self._put(m, color, alpha)

    def ellipse(self, box, color, alpha=255):
        m, d = self._mask()
        d.ellipse([v * SS for v in box], fill=255)
        self._put(m, color, alpha)

    def rect(self, box, color, alpha=255, radius=0):
        m, d = self._mask()
        d.rounded_rectangle([v * SS for v in box], radius=radius * SS, fill=255)
        self._put(m, color, alpha)

    def line(self, pts, color, width, alpha=255):
        m, d = self._mask()
        d.line([(x * SS, y * SS) for x, y in pts], fill=255, width=int(width * SS), joint="curve")
        for x, y in (pts[0], pts[-1]):  # round caps
            r = width * SS / 2
            d.ellipse([x * SS - r, y * SS - r, x * SS + r, y * SS + r], fill=255)
        self._put(m, color, alpha)

    def crescent(self, x, y, r, color, dx, dy):
        m, d = self._mask()
        d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=255)
        r2 = r * 0.9
        d.ellipse([(x + dx - r2) * SS, (y + dy - r2) * SS, (x + dx + r2) * SS, (y + dy + r2) * SS], fill=0)
        self._put(m, color)

    # -- soft light --
    def glow(self, x, y, r, color, alpha):
        yy, xx = np.ogrid[0:H, 0:W]
        d2 = ((xx - x) ** 2 + (yy - y) ** 2) / float(r * r)
        a = np.clip(1 - np.sqrt(d2), 0, 1) ** 1.6 * alpha
        layer = np.zeros((H, W, 4), np.uint8)
        layer[..., :3] = rgb(color)
        layer[..., 3] = a.astype(np.uint8)
        self.img.alpha_composite(Image.fromarray(layer))

    def vfade(self, y0, y1, color, a0, a1):
        """Vertical alpha band (mist, light from the sea)."""
        layer = np.zeros((H, W, 4), np.uint8)
        layer[..., :3] = rgb(color)
        ys = np.arange(H)
        a = np.interp(ys, [y0, y1], [a0, a1])
        a[ys < y0] = 0
        layer[..., 3] = a[:, None].astype(np.uint8)
        self.img.alpha_composite(Image.fromarray(layer))

    def stars(self, n, ymax, color="#FFFFFF", amin=60, amax=230):
        layer = Image.new("RGBA", (W, H), rgb(color) + (0,))
        d = ImageDraw.Draw(layer)
        for _ in range(n):
            x, y = self.rng.uniform(0, W), self.rng.uniform(0, ymax)
            r = self.rng.uniform(0.7, 2.2)
            a = int(self.rng.uniform(amin, amax) * (1 - 0.6 * y / ymax))
            d.ellipse([x - r, y - r, x + r, y + r], fill=rgb(color) + (a,))
        self.img.alpha_composite(layer)

    def glints(self, n, y0, y1, color, cx=None, spread=None):
        layer = Image.new("RGBA", (W, H), rgb(color) + (0,))
        d = ImageDraw.Draw(layer)
        for _ in range(n):
            y = self.rng.uniform(y0, y1)
            depth = (y - y0) / (y1 - y0)
            x = self.rng.normal(cx, spread * (0.2 + depth)) if cx is not None else self.rng.uniform(0, W)
            ln = self.rng.uniform(6, 34) * (0.5 + depth)
            a = int(self.rng.uniform(70, 210) * (1 - 0.4 * depth))
            d.line([x - ln / 2, y, x + ln / 2, y], fill=rgb(color) + (a,), width=2)
        self.img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.7)))

    def ridge(self, base, color, seed, amp=1.0, alpha=255):
        rnd = np.random.default_rng(seed)
        pts = [(0, H), (0, base)]
        x, up = 0.0, True
        while x < W:
            x += 140 + rnd.integers(0, 200)
            h = (150 + rnd.integers(0, 230)) * amp if up else rnd.integers(0, 60)
            pts.append((min(x, W), base - h))
            up = not up
        pts += [(W, base), (W, H)]
        self.poly(pts, color, alpha)

    def hills(self, base, amp, freq, phase, color, alpha=255):
        pts = [(0, H)]
        for x in range(0, W + 16, 16):
            pts.append((x, base + amp * math.sin(x / W * 2 * math.pi * freq + phase)))
        pts.append((W, H))
        self.poly(pts, color, alpha)

    def waves(self, base, amp, freq, phase, color, alpha=255):
        pts = [(0, H)]
        for x in range(0, W + 16, 16):
            t = x / W * 2 * math.pi
            pts.append((x, base + amp * math.sin(t * freq + phase) + amp * 0.38 * math.sin(t * freq * 2.3 + phase * 1.7)))
        pts.append((W, H))
        self.poly(pts, color, alpha)

    def pine(self, x, base, height, width, color):
        for i in range(4):
            top = base - height + i * height * 0.2
            bottom = base - height * max(0.62 - i * 0.18, 0.05) + height * 0.25
            half = width * (0.38 + i * 0.2) / 2
            self.poly([(x, top), (x - half, bottom), (x + half, bottom)], color)
        self.rect([x - width * 0.03, base - height * 0.1, x + width * 0.03, base + 40], color)

    def finish(self, title, sub, shadow):
        big = ImageFont.truetype(str(FONT_DIR / "Nunito-Light.ttf"), int(H * 0.15))
        small = ImageFont.truetype(str(FONT_DIR / "Nunito-Regular.ttf"), int(H * 0.032))
        cy = H * 0.30
        bh = big.getbbox("Luna")[3]
        ym, ys = cy - bh * 0.62, cy + bh * 0.42

        def spaced(d, y, text, font, sp, fill):
            w = sum(d.textlength(ch, font=font) for ch in text) + sp * (len(text) - 1)
            x = W / 2 - w / 2
            for ch in text:
                d.text((x, y), ch, font=font, fill=fill)
                x += d.textlength(ch, font=font) + sp

        sh = Image.new("RGBA", (W, H), rgb(shadow) + (0,))
        d = ImageDraw.Draw(sh)
        spaced(d, ym + H * 0.004, "Luna", big, H * 0.004, rgb(shadow) + (95,))
        spaced(d, ys + H * 0.002, "LINUX", small, H * 0.022, rgb(shadow) + (95,))
        self.img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(H * 0.006)))
        tx = Image.new("RGBA", (W, H), rgb(title) + (0,))
        d = ImageDraw.Draw(tx)
        spaced(d, ym, "Luna", big, H * 0.004, rgb(title) + (255,))
        spaced(d, ys, "LINUX", small, H * 0.022, rgb(sub) + (240,))
        self.img.alpha_composite(tx)
        # film grain against banding
        a = np.asarray(self.img.convert("RGB")).astype(np.int16)
        a += self.rng.normal(0, 1.5, (H, W, 1)).astype(np.int16)
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


SUN_X, SUN_Y = W * 0.78, H * 0.20


def sun_or_moon(c, dark, glow_col, moon="#EEF6FF", sun="#FFF8E6", crescent=True):
    c.glow(SUN_X, SUN_Y, H * 0.42, glow_col, 120 if dark else 150)
    if dark and crescent:
        c.crescent(SUN_X, SUN_Y, H * 0.058, moon, H * 0.026, -H * 0.014)
    else:
        c.circle(SUN_X, SUN_Y, H * 0.058, moon if dark else sun)


# ───────────────────────────── scenes ─────────────────────────────
def horizon(dark, sky, sea, wave_cols, glint, glow_col):
    hz = H * 0.58
    c = Canvas([(0, sky[0]), (hz / H * 0.6, sky[1]), (hz / H - 0.001, sky[2]),
                (hz / H, sea[0]), (hz / H + 0.15, sea[1]), (1, sea[2])])
    if dark:
        c.stars(650, hz * 0.9)
    sun_or_moon(c, dark, glow_col)
    for i, col in enumerate(wave_cols):
        c.waves(hz + H * (0.05 + i * 0.085), 6 + i * 6, 3.0 - i * 0.55, 0.4 + i * 1.3, col, 150 + i * 25)
    c.glints(1000, hz + 6, H * 0.98, glint, SUN_X, W * 0.035 if dark else W * 0.05)
    c.glints(300, hz + 6, H * 0.98, glint)
    return c


def sc_ocean(dark):
    if dark:
        return horizon(dark, ["#020B16", "#041C33", "#0B3A5C"], ["#0A3A5C", "#06304F", "#02111F"],
                       ["#0E4A70", "#0A3A5C", "#06304F", "#031A30"], "#BDEBFF", "#146A94")
    return horizon(dark, ["#7CCBF0", "#BDEBFF", "#E6F9FF"], ["#8FD8F5", "#4FB6E8", "#1E6FB5"],
                   ["#8FD8F5", "#4FB6E8", "#2A8BD0", "#1E6FB5"], "#FFFFFF", "#FFF8E8")


def sc_teal(dark):
    if dark:
        return horizon(dark, ["#060B0E", "#0B1E26", "#123845"], ["#0D3340", "#08222C", "#03090C"],
                       ["#124555", "#0B3440", "#072631", "#041820"], "#A9EDFF", "#1C5566")
    return horizon(dark, ["#8FD3EA", "#CDEFF9", "#F2FBFD"], ["#9FDDF0", "#4FB3CC", "#006780"],
                   ["#84D2E8", "#4FB3CC", "#1E8FAA", "#006780"], "#FFFFFF", "#FFF8E8")


def sc_lagoon(dark):
    c = Canvas([(0, "#06182B" if dark else "#C9ECFF"), (1, "#0B3A57" if dark else "#4FB4E8")])
    if dark:
        c.stars(500, H * 0.45)
    sun_or_moon(c, dark, "#4FB4E8" if dark else "#FFFFFF")
    for i, (col, base, ph) in enumerate([("#5CD6D0", 0.55, 0.9), ("#2F9BE0", 0.65, 2.4),
                                         ("#2563EB", 0.76, 3.6), ("#16348F", 0.87, 5.0)]):
        pts = [(0, H)]
        for x in range(0, W + 16, 16):
            t = x / W * 2 * math.pi
            pts.append((x, H * base + math.sin(t + ph) * 70 + math.sin(t * 2 + ph * 1.7) * 26))
        pts.append((W, H))
        c.poly(pts, col, (120 if dark else 150) + i * 18)
    return c


def mountains(dark, sky_n, sky_d, ridges_n, ridges_d, sun, seed):
    c = Canvas([(0, (sky_n if dark else sky_d)[0]), (1, (sky_n if dark else sky_d)[1])])
    if dark:
        c.stars(450, H * 0.5)
    c.glow(SUN_X, SUN_Y, H * 0.42, sun, 90 if dark else 140)
    c.circle(SUN_X, SUN_Y, H * 0.05, "#F4F6FF" if dark else "#FFF2C2")
    for i, col in enumerate(ridges_n if dark else ridges_d):
        c.ridge(H * (0.74 + i * 0.09), col, seed + i, amp=1.0 - i * 0.2)
    c.vfade(H * 0.8, H, "#FFFFFF", 0, 22 if dark else 45)
    return c


def sc_glacier(dark):
    return mountains(dark, ("#04141F", "#14506A"), ("#E3FBFF", "#B5EEF8"),
                     ["#1E6A86", "#124D66", "#0A3347"], ["#8FD3E6", "#5FB6D0", "#3C94B4"], "#9AF0FF", 14)


def sc_alps(dark):
    return mountains(dark, ("#0A1230", "#3A4A8A"), ("#CFE6FF", "#F3FAFF"),
                     ["#2B3A72", "#1D2A58", "#121C3E"], ["#9DB8E0", "#6F8FC4", "#4A6AA6"], "#BFD4FF", 3)


def sc_aurora(dark):
    c = Canvas([(0, "#070618" if dark else "#EAE5FF"), (1, "#112A4E" if dark else "#BBD8FF")])
    if dark:
        c.stars(600, H * 0.55)
    for k, (y0, col, waves) in enumerate([(0.03, "#35E0B5", 0.9), (0.09, "#8B7CF6", 1.3), (0.16, "#4DB5F2", 0.7)]):
        base = H * y0
        band = Image.new("RGBA", (W, H), rgb(col) + (0,))
        xs = np.arange(W)
        top = base + 60 * np.sin(xs / W * 2 * np.pi * waves + k)
        bot = base + 300 + 60 * np.sin(xs / W * 2 * np.pi * waves + k + 1.2)
        yy = np.arange(H)[:, None]
        t = np.clip((yy - top[None, :]) / np.maximum(bot - top, 1)[None, :], -1, 2)
        soft = np.clip(t / 0.18, 0, 1)  # fade in at the top edge too
        arr = np.where((t >= 0) & (t <= 1), np.clip(1 - t, 0, 1) ** 1.3 * soft, 0) * (170 if dark else 90)
        band.putalpha(Image.fromarray(arr.astype(np.uint8)))
        c.img.alpha_composite(band)
    c.hills(H * 0.70, 70, 1.3, 0.4, "#0A1B3C" if dark else "#C7D7F2")
    c.hills(H * 0.78, 50, 1.8, 2.0, "#07142E" if dark else "#A9BFE6")
    for x, hgt in [(80, 420), (330, 330), (2100, 450), (2330, 360), (2520, 420)]:
        c.pine(x, H * 0.95, hgt, 220, "#030A1B" if dark else "#6F8AC0")
    c.vfade(H * 0.82, H, "#FFFFFF", 0, 22 if dark else 45)
    return c


def sc_forestowl(dark):
    col = lambda n, d: n if dark else d
    c = Canvas([(0, col("#071A16", "#D4EBDD")), (1, col("#14382C", "#9BCDB2"))])
    if dark:
        c.stars(350, H * 0.5)
    c.glow(SUN_X, SUN_Y, H * 0.42, col("#FFFAD2", "#FFFAD2"), 110 if dark else 150)
    c.circle(SUN_X, SUN_Y, H * 0.055, col("#F4F0CC", "#FFFFFF"))
    far, mid, near = col("#0E2D24", "#B2D8C3"), col("#0A241C", "#86BFA2"), col("#05140F", "#5E9C80")
    for i, x in enumerate(range(-40, W + 200, 230)):
        c.pine(x, H * 0.80, 380 + (i * 97) % 160, 240, far)
    for i, x in enumerate(range(60, W + 200, 330)):
        c.pine(x, H * 0.88, 460 + (i * 71) % 180, 290, mid)
    # owl on a branch (left)
    s, ox, by = 0.62, W * 0.20, H * 0.62
    c.rect([-40, by, W * 0.36, by + 34 * s], col("#1D130C", "#4D3A29"), radius=17 * s)
    body, belly = col("#2D2218", "#6A503A"), col("#5A4632", "#B79A78")
    c.ellipse([ox - 135 * s, by - 330 * s, ox + 135 * s, by + 6 * s], body)
    c.ellipse([ox - 85 * s, by - 270 * s, ox + 85 * s, by - 10 * s], belly)
    c.circle(ox, by - 360 * s, 112 * s, body)
    c.poly([(ox - 100 * s, by - 430 * s), (ox - 60 * s, by - 500 * s), (ox - 25 * s, by - 445 * s)], body)
    c.poly([(ox + 100 * s, by - 430 * s), (ox + 60 * s, by - 500 * s), (ox + 25 * s, by - 445 * s)], body)
    for dx in (-44, 44):
        c.circle(ox + dx * s, by - 362 * s, 56 * s, belly)
        c.glow(ox + dx * s, by - 362 * s, 70 * s, "#FFC53D", 130 if dark else 60)
        c.circle(ox + dx * s, by - 362 * s, 33 * s, col("#FFC53D", "#F2A81D"))
        c.circle(ox + dx * s, by - 362 * s, 15 * s, "#0A0705")
    c.poly([(ox - 14 * s, by - 340 * s), (ox + 14 * s, by - 340 * s), (ox, by - 306 * s)], col("#D98A2B", "#C9761A"))
    for i, x in enumerate(range(-80, W + 200, 520)):
        c.pine(x, H * 1.02, 520 + (i * 53) % 200, 340, near)
    c.vfade(H * 0.8, H, "#E6FFF0", 0, 40 if dark else 90)
    return c


def sc_sakura(dark):
    c = Canvas([(0, "#1A0F2E" if dark else "#FFF0F5"), (1, "#5A2358" if dark else "#FFB7C9")])
    if dark:
        c.stars(350, H * 0.5)
    c.glow(SUN_X, SUN_Y, H * 0.32, "#FFE0F0" if dark else "#FFFFFF", 130)
    c.circle(SUN_X, SUN_Y, H * 0.055, "#FFF5FA" if dark else "#FFFFFF")
    for i, colr in enumerate(["#3A1A44" if dark else "#F7A9C2", "#2A1033" if dark else "#EE8DB0"]):
        c.hills(H * (0.80 + i * 0.09), 40, 1.5, i, colr)
    # branch from the top-left corner, blossoms along it
    bark = "#2A1220" if dark else "#6B4A44"
    def qcurve(p0, p1, p2, n=40):
        return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in np.linspace(0, 1, n)]
    main = qcurve((-40, 90), (330, 210), (600, 150)) + qcurve((600, 150), (720, 120), (800, 180))[1:]
    c.line(main, bark, 28)
    c.line(qcurve((330, 185), (370, 330), (480, 380)), bark, 15)
    c.line(qcurve((200, 150), (220, 50), (340, 20)), bark, 13)
    tones = ["#FF9CC8", "#FFC2DE", "#E57AB0"] if dark else ["#FF8FB8", "#FFC2D8", "#FFFFFF"]
    rnd = np.random.default_rng(4)
    for _ in range(190):
        x, y = main[rnd.integers(0, len(main))]
        c.circle(x + rnd.normal(0, 60), y + rnd.normal(0, 45), 10 + rnd.integers(0, 15),
                 tones[rnd.integers(0, 3)], 190 + rnd.integers(0, 60))
    for _ in range(40):  # falling petals
        c.ellipse([(x := rnd.uniform(0, W)), (y := rnd.uniform(H * 0.4, H * 0.95)), x + 14, y + 9],
                  tones[rnd.integers(0, 3)], 170)
    return c


def sc_synthwave(dark):
    c = Canvas([(0, "#12002E" if dark else "#FFE0B8"), (0.55, "#5A1A8A" if dark else "#FF9FB0"),
                (1, "#FF4F8B" if dark else "#C48BFF")])
    if dark:
        c.stars(300, H * 0.45)
    hz = H * 0.72
    sx, sy, r = W * 0.5, hz - H * 0.02, H * 0.21
    c.glow(sx, sy, r * 1.9, "#FF4F8B" if dark else "#FFD08A", 120)
    # gradient sun, cut by slits toward the bottom
    yy = np.linspace(0, 1, H)
    m, d = c._mask()
    d.ellipse([(sx - r) * SS, (sy - r) * SS, (sx + r) * SS, (sy + r) * SS], fill=255)
    stripe = "#5A1A8A" if dark else "#FF9FB0"
    for i in range(7):
        y = sy + r * 0.12 + i * r * 0.13
        d.rectangle([0, y * SS, W * SS, (y + 4 + i * 2.2) * SS], fill=0)
    m = m.resize((W, H), Image.LANCZOS)
    top, bot = np.array(rgb("#FFE066"), np.float32), np.array(rgb("#FF3D81"), np.float32)
    t = np.interp(yy, [(sy - r) / H, (sy + r) / H], [0, 1])[:, None]
    col = (top * (1 - t) + bot * t).astype(np.uint8)
    layer = Image.fromarray(np.repeat(col[:, None, :], W, 1)).convert("RGBA")
    layer.putalpha(m)
    c.img.alpha_composite(layer)
    mount = "#1A0540" if dark else "#8A5BC0"
    c.poly([(0, hz), (300, hz - 230), (560, hz - 90), (820, hz - 260), (1100, hz)], mount)
    c.poly([(1460, hz), (1740, hz - 250), (2000, hz - 110), (2260, hz - 230), (2560, hz)], mount)
    c.rect([0, hz, W, H], "#10002A" if dark else "#6E3FA8")
    grid = "#FF4FD8" if dark else "#FFE7FA"
    for i in range(-14, 15):
        c.line([(W / 2 + i * 70, hz), (W / 2 + i * 340, H)], grid, 2.5, 200)
    for k in range(1, 9):
        y = hz + (H - hz) * (k / 8) ** 1.8
        c.line([(0, y), (W, y)], grid, 2.5, 170)
    return c


def sc_galaxy(dark):
    c = Canvas([(0, "#05050F" if dark else "#EDEBFF"), (1, "#1A1038" if dark else "#B8B0F5")])
    c.glow(W * 0.18, H * 0.35, H * 0.7, "#6A3CFF" if dark else "#B9A8FF", 120 if dark else 110)
    c.glow(W * 0.55, H * 0.85, H * 0.6, "#FF3CA8" if dark else "#FFB8DC", 95 if dark else 100)
    c.glow(W * 0.92, H * 0.55, H * 0.5, "#2AA8FF" if dark else "#A8DCFF", 80 if dark else 90)
    c.stars(900 if dark else 380, H, "#FFFFFF" if dark else "#8C84D9")
    # ringed planet
    px, py, pr = W * 0.80, H * 0.70, H * 0.12
    ring = (255, 215, 165)
    def ring_layer(front):
        lay = Image.new("RGBA", (W * SS, H * SS), ring + (0,))
        d = ImageDraw.Draw(lay)
        box = [(px - pr * 2) * SS, (py - pr * 0.6) * SS, (px + pr * 2) * SS, (py + pr * 0.6) * SS]
        d.arc(box, 0 if front else 180, 180 if front else 360, fill=ring + (160 if dark else 130,), width=int(14 * SS))
        lay = lay.resize((W, H), Image.LANCZOS).rotate(-14, center=(px, py), resample=Image.BICUBIC)
        c.img.alpha_composite(lay)
    ring_layer(False)
    m, d = c._mask()
    d.ellipse([(px - pr) * SS, (py - pr) * SS, (px + pr) * SS, (py + pr) * SS], fill=255)
    m = m.resize((W, H), Image.LANCZOS)
    a, b = np.array(rgb("#FFB27A" if dark else "#FFCFA8"), np.float32), np.array(rgb("#B04A8A" if dark else "#D98AB0"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    t = np.clip(((xx - (px - pr)) + (yy - (py - pr))) / (4 * pr), 0, 1)[..., None]
    layer = Image.fromarray((a * (1 - t) + b * t).astype(np.uint8)).convert("RGBA")
    layer.putalpha(m)
    c.img.alpha_composite(layer)
    ring_layer(True)
    return c


def sc_graphite(dark):
    col = lambda n, d: n if dark else d
    c = Canvas([(0, col("#0B0D10", "#F1F3F6")), (1, col("#2B3037", "#C4CAD2"))])
    if dark:
        c.stars(400, H * 0.45)
    c.glow(SUN_X, SUN_Y, H * 0.42, "#E6ECF5", 90 if dark else 140)
    c.circle(SUN_X, SUN_Y, H * 0.055, col("#E9EDF4", "#FFFFFF"))
    rnd = np.random.default_rng(5)
    for base, hmin, hmax, colr, lit in [(H * 0.86, 150, 420, col("#1A1E24", "#B4BCC6"), False),
                                        (H, 120, 380, col("#101317", "#8E98A4"), True)]:
        x = -20.0
        while x < W:
            w = 90 + rnd.uniform(0, 140)
            h = rnd.uniform(hmin, hmax)
            c.rect([x, base - h, x + w, H], colr)
            if rnd.random() < 0.25:
                c.rect([x + w / 2 - 3, base - h - 60, x + w / 2 + 3, base - h], colr)
            if lit:
                wy = base - h + 24
                while wy < base - 24:
                    wx = x + 12
                    while wx < x + w - 20:
                        if rnd.random() < (0.35 if dark else 0.10):
                            c.rect([wx, wy, wx + 10, wy + 15], col("#F6D58A", "#FFFFFF"))
                        wx += 26
                    wy += 38
            x += w + 6
    return c


def sc_flat(day_hex, night_hex):
    def f(dark):
        return Canvas([(0, night_hex if dark else day_hex), (1, night_hex if dark else day_hex)])
    return f


# id: (name, accent day, accent night, scene)
THEMES = {
    "ocean":     ("Ocean",       "#1A8FD0", "#4FC3F0", sc_ocean),
    "teal":      ("Teal",        "#006A80", "#4FB3CC", sc_teal),
    "lagoon":    ("Lagoon",      "#1D7FD1", "#4FB4E8", sc_lagoon),
    "glacier":   ("Glacier",     "#1AA6C8", "#4FD8F5", sc_glacier),
    "alps":      ("Alps",        "#4B7BD8", "#7FA6FF", sc_alps),
    "aurora":    ("Aurora",      "#6D4AE0", "#8B7CF6", sc_aurora),
    "forestowl": ("Forest Owl",  "#2E9E6B", "#58D6A0", sc_forestowl),
    "sakura":    ("Sakura",      "#E0457A", "#FF7AA8", sc_sakura),
    "synth":     ("Synthwave",   "#E0298F", "#FF4FB0", sc_synthwave),
    "galaxy":    ("Galaxy",      "#6D5BFF", "#9A8CFF", sc_galaxy),
    "graphite":  ("Graphite",    "#4B5563", "#9CA3AF", sc_graphite),
    "flat_red":    ("Flat Red",    "#E53935", "#FF5C58", sc_flat("#FF8A80", "#4A0F0D")),
    "flat_orange": ("Flat Orange", "#FB8C00", "#FFA733", sc_flat("#FFCC80", "#4A2A00")),
    "flat_yellow": ("Flat Yellow", "#E0B000", "#FFD21F", sc_flat("#FFF176", "#3F3400")),
    "flat_green":  ("Flat Green",  "#2E9E48", "#4FD66E", sc_flat("#A5E6AE", "#0E3A1A")),
    "flat_blue":   ("Flat Blue",   "#1E6FE0", "#4D93FF", sc_flat("#90BFFF", "#0B2A5C")),
    "flat_pink":   ("Flat Pink",   "#E0306E", "#FF5C94", sc_flat("#FFA6C4", "#4A0F27")),
    "flat_black":  ("Flat Black",  "#6B7280", "#9CA3AF", sc_flat("#D9DCE0", "#000000")),
}

KEYS = ["background", "surface", "surface_container", "surface_container_high", "on_surface",
        "on_surface_variant", "primary", "on_primary", "primary_container", "on_primary_container",
        "secondary", "secondary_container", "on_secondary_container", "tertiary", "error",
        "outline", "outline_variant"]


def matugen(seed, mode):
    out = subprocess.run(["matugen", "color", "hex", seed, "--json", "hex", "--dry-run",
                          "-m", mode, "-t", "scheme-fidelity"],
                         capture_output=True, text=True, cwd="/tmp", check=True).stdout
    cols = json.loads(out)["colors"]
    return {k: cols[k][mode]["color"].lstrip("#").upper() for k in KEYS}


# Material's dark surfaces are almost neutral grey, so every night theme looked the
# same. Blend a little of the theme accent into the dark surfaces (a few %, more for
# raised containers) so Sakura nights are plum, Forest Owl green, Synthwave purple.
TINT_NIGHT = {"background": 0.06, "surface": 0.06, "surface_container": 0.09,
              "surface_container_high": 0.11, "outline_variant": 0.10}


def tint_night(pal, accent):
    a = [int(accent.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    out = dict(pal)
    for k, amt in TINT_NIGHT.items():
        c = [int(pal[k][i:i + 2], 16) for i in (0, 2, 4)]
        out[k] = "".join(f"{round(x + (y - x) * amt):02X}" for x, y in zip(c, a))
    return out


# Material's light surfaces are all but white as well: search, cards and pills melted into
# the bar. Tint them with the accent, and the raised one until it clearly stands out.
TINT_DAY = {"background": 0.03, "surface": 0.03, "surface_container": 0.07, "outline_variant": 0.12}
DAY_STEP = 1.15      # contrast between surface_container_high and surface_container


def contrast(a, b):
    def lum(h):
        f = [(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
             for c in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))]
        return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def mix(c, accent, amt):
    a = accent.lstrip("#")
    return "".join(f"{round(int(c[i:i + 2], 16) * (1 - amt) + int(a[i:i + 2], 16) * amt):02X}" for i in (0, 2, 4))


def tint_day(pal, accent):
    out = dict(pal)
    for k, amt in TINT_DAY.items():
        out[k] = mix(pal[k], accent, amt)
    for pct in range(7, 41):
        out["surface_container_high"] = mix(pal["surface_container_high"], accent, pct / 100)
        if contrast(out["surface_container_high"], out["surface_container"]) >= DAY_STEP:
            break
    return out


def main():
    out = Path(sys.argv[1])
    only = set(sys.argv[2:])
    (out / "themes").mkdir(parents=True, exist_ok=True)
    (out / "backgrounds").mkdir(parents=True, exist_ok=True)
    for tid, (name, acc_d, acc_n, scene) in THEMES.items():
        if only and tid not in only:
            continue
        day, night = tint_day(matugen(acc_d, "light"), acc_d), tint_night(matugen(acc_n, "dark"), acc_n)
        with open(out / "themes" / f"{tid}.palette", "w") as f:
            f.write(f'# LUNA theme "{name}" — generated by gen-themes.py\nNAME="{name}"\n')
            f.write(f"ACCENT_DAY={acc_d.lstrip('#')}\nACCENT_NIGHT={acc_n.lstrip('#')}\n")
            for k in KEYS:
                f.write(f"day_{k}={day[k]}  night_{k}={night[k]}\n")
        imgs = []
        for mode, pal, dark in (("day", day, False), ("night", night, True)):
            c = scene(dark)
            if dark:
                img = c.finish("#" + "F2F7FA", "#" + pal["primary"], "#000000")
            else:
                img = c.finish("#" + pal["primary"], "#" + pal["on_surface_variant"], "#FFFFFF")
            img.save(out / "backgrounds" / f"{tid}-{mode}.jpg", quality=90, optimize=True, progressive=True)
            imgs.append(img)
        # picker preview: left half day, right half night, rounded
        pw, ph = 320, 180
        prev = Image.new("RGB", (pw, ph))
        prev.paste(imgs[0].resize((pw, ph), Image.LANCZOS).crop((0, 0, pw // 2, ph)), (0, 0))
        prev.paste(imgs[1].resize((pw, ph), Image.LANCZOS).crop((pw // 2, 0, pw, ph)), (pw // 2, 0))
        mask = Image.new("L", (pw * 4, ph * 4), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw * 4, ph * 4], radius=72, fill=255)
        prev = prev.convert("RGBA")
        prev.putalpha(mask.resize((pw, ph), Image.LANCZOS))
        prev.save(out / "themes" / f"{tid}.png")
        print(f"{tid:12s} day={day['primary']} night={night['primary']}")


if __name__ == "__main__":
    main()
