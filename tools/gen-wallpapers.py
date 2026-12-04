#!/usr/bin/env python3
"""Generate LUNA day/night ocean wallpapers in the Material 3 ocean palette.

Usage: gen-wallpapers.py OUT_DIR [WIDTH HEIGHT]
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
W = int(sys.argv[2]) if len(sys.argv) > 2 else 2560
H = int(sys.argv[3]) if len(sys.argv) > 3 else 1440
HORIZON = 0.58  # fraction of height

rng = np.random.default_rng(7)


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def vgrad(stops, h):
    """Vertical gradient from list of (pos, hex)."""
    ys = np.linspace(0, 1, h)
    out = np.zeros((h, 3), np.float32)
    pos = [p for p, _ in stops]
    cols = [hexrgb(c) for _, c in stops]
    for ch in range(3):
        out[:, ch] = np.interp(ys, pos, [c[ch] for c in cols])
    return out


def glow(img, cx, cy, r, color, strength):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    a = np.clip(np.exp(-d * d) * strength, 0, 1)[..., None]
    return img * (1 - a) + hexrgb(color) * a


def disc(img, cx, cy, r, color, soft=2.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    a = np.clip((r - d) / soft, 0, 1)[..., None]
    return img * (1 - a) + hexrgb(color) * a


def crescent(img, cx, cy, r, ox, oy, color, soft=2.5):
    """Moon disc minus an offset disc: only the lit sliver is painted."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    moon = np.clip((r - np.hypot(xx - cx, yy - cy)) / soft, 0, 1)
    shadow = np.clip((r * 0.9 - np.hypot(xx - cx - ox, yy - cy - oy)) / (soft * 3), 0, 1)
    a = (moon * (1 - shadow))[..., None]
    return img * (1 - a) + hexrgb(color) * a


def waves(img, layers):
    """Layered sine waves below the horizon. layers: (y_frac, amp, freq, phase, hex, alpha)."""
    xx = np.arange(W, dtype=np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None]
    for yf, amp, freq, ph, col, alpha in layers:
        crest = (yf * H
                 + amp * np.sin(xx / W * freq * 2 * math.pi + ph)
                 + amp * 0.35 * np.sin(xx / W * freq * 4.7 * math.pi + ph * 1.7))
        a = np.clip((yy - crest[None, :]) / 3.0, 0, 1)[..., None] * alpha
        img = img * (1 - a) + hexrgb(col) * a
    return img


def sparkles(img, n, y0, y1, color, path_x=None, path_w=None, size=(6, 40)):
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    c = tuple(int(v) for v in hexrgb(color))
    # colour everywhere, only alpha varies -> blur doesn't darken the glints
    layer = Image.new("RGBA", (W, H), c + (0,))
    px = layer.load()
    for _ in range(n):
        y = int(rng.uniform(y0, y1) * H)
        depth = (y / H - y0) / (y1 - y0)
        if path_x is not None:
            spread = path_w * (0.15 + depth)
            x = int(rng.normal(path_x, spread))
        else:
            x = int(rng.uniform(0, W))
        ln = int(rng.uniform(*size) * (0.4 + depth))
        al = int(rng.uniform(80, 220) * (1 - 0.5 * depth))
        for dx in range(ln):
            xi = x + dx - ln // 2
            if 0 <= xi < W and 0 <= y < H:
                fade = 1 - abs(dx - ln / 2) / (ln / 2 + 1)
                px[xi, y] = c + (int(al * fade),)
    layer = layer.filter(ImageFilter.GaussianBlur(0.8))
    out = Image.alpha_composite(out.convert("RGBA"), layer).convert("RGB")
    return np.asarray(out).astype(np.float32)


def stars(img, n):
    for _ in range(n):
        x, y = int(rng.uniform(0, W)), int(rng.uniform(0, HORIZON * H * 0.85))
        b = rng.uniform(0.25, 1.0) * (1 - y / (HORIZON * H))
        r = 1 if rng.random() < 0.85 else 2
        img[max(0, y - r + 1):y + r, max(0, x - r + 1):x + r] = (
            img[max(0, y - r + 1):y + r, max(0, x - r + 1):x + r] * (1 - b) + hexrgb("#DEF4FF") * b)
    return img


def compose(sky, sea):
    hz = int(HORIZON * H)
    img = np.zeros((H, W, 3), np.float32)
    img[:hz] = vgrad(sky, hz)[:, None, :]
    img[hz:] = vgrad(sea, H - hz)[:, None, :]
    return img


def day():
    img = compose(
        [(0, "#8FD3EA"), (0.55, "#CDEFF9"), (1, "#F2FBFD")],
        [(0, "#9FDDF0"), (0.35, "#4FB3CC"), (1, "#006780")],
    )
    sx, sy = W * 0.77, H * HORIZON * 0.62
    img = glow(img, sx, sy, H * 0.45, "#FFF8E8", 0.55)
    img = glow(img, sx, sy, H * 0.12, "#FFFFFF", 0.8)
    img = disc(img, sx, sy, H * 0.055, "#FFFDF6", 2.5)
    img = waves(img, [
        (HORIZON + 0.05, 6, 3.0, 0.4, "#84D2E8", 0.45),
        (HORIZON + 0.12, 10, 2.2, 1.9, "#4FB3CC", 0.55),
        (HORIZON + 0.22, 16, 1.6, 3.1, "#1E8FAA", 0.6),
        (HORIZON + 0.34, 22, 1.2, 0.8, "#006780", 0.7),
    ])
    img = sparkles(img, 900, HORIZON + 0.01, 0.98, "#FFFFFF", path_x=sx, path_w=W * 0.05)
    img = sparkles(img, 350, HORIZON + 0.01, 0.98, "#E6F7FC", size=(4, 18))
    return img


def night():
    img = compose(
        [(0, "#060B0E"), (0.55, "#0B1E26"), (1, "#123845")],
        [(0, "#0D3340"), (0.4, "#08222C"), (1, "#03090C")],
    )
    img = stars(img, 700)
    mx, my = W * 0.77, H * HORIZON * 0.42
    img = glow(img, mx, my, H * 0.5, "#1C5566", 0.45)
    img = glow(img, mx, my, H * 0.13, "#84D2E8", 0.35)
    img = crescent(img, mx, my, H * 0.06, H * 0.026, -H * 0.014, "#DEF4FF")
    img = waves(img, [
        (HORIZON + 0.05, 6, 3.0, 0.4, "#124555", 0.6),
        (HORIZON + 0.12, 10, 2.2, 1.9, "#0B3440", 0.6),
        (HORIZON + 0.22, 16, 1.6, 3.1, "#072631", 0.65),
        (HORIZON + 0.34, 22, 1.2, 0.8, "#041820", 0.75),
    ])
    img = sparkles(img, 1100, HORIZON + 0.01, 0.98, "#A9EDFF", path_x=mx, path_w=W * 0.035)
    img = sparkles(img, 150, HORIZON + 0.01, 0.98, "#84D2E8", size=(4, 14))
    return img


FONT_DIR = Path("/usr/share/fonts/TTF")


def spaced_width(draw, text, font, spacing):
    return sum(draw.textlength(ch, font=font) for ch in text) + spacing * (len(text) - 1)


def draw_spaced(draw, cx, y, text, font, spacing, fill):
    x = cx - spaced_width(draw, text, font, spacing) / 2
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + spacing


def title(img, main_col, sub_col, shadow_col):
    """Centered 'Luna' with 'Linux' underneath, in the sky above the horizon."""
    from PIL import ImageDraw, ImageFont
    big = ImageFont.truetype(str(FONT_DIR / "Roboto-Light.ttf"), int(H * 0.15))
    small = ImageFont.truetype(str(FONT_DIR / "Roboto-Regular.ttf"), int(H * 0.032))
    cy = H * HORIZON * 0.5
    big_h = big.getbbox("Luna")[3]
    y_main = cy - big_h * 0.62
    y_sub = cy + big_h * 0.42

    base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    # soft shadow for legibility
    sh = Image.new("RGBA", (W, H), shadow_col + (0,))
    d = ImageDraw.Draw(sh)
    draw_spaced(d, W / 2, y_main + H * 0.004, "Luna", big, H * 0.004, shadow_col + (90,))
    draw_spaced(d, W / 2, y_sub + H * 0.002, "LINUX", small, H * 0.022, shadow_col + (90,))
    sh = sh.filter(ImageFilter.GaussianBlur(H * 0.006))
    base = Image.alpha_composite(base, sh)

    txt = Image.new("RGBA", (W, H), main_col + (0,))
    d = ImageDraw.Draw(txt)
    draw_spaced(d, W / 2, y_main, "Luna", big, H * 0.004, main_col + (255,))
    draw_spaced(d, W / 2, y_sub, "LINUX", small, H * 0.022, sub_col + (235,))
    base = Image.alpha_composite(base, txt).convert("RGB")
    return np.asarray(base).astype(np.float32)


def rgb(h):
    return tuple(int(v) for v in hexrgb(h))


def save(img, name):
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    # gentle film grain to avoid gradient banding
    noise = rng.normal(0, 1.6, (H, W, 1))
    im = Image.fromarray(np.clip(np.asarray(im) + noise, 0, 255).astype(np.uint8))
    OUT.mkdir(parents=True, exist_ok=True)
    im.save(OUT / f"{name}.png", optimize=True)
    im.resize((960, 540), Image.LANCZOS).save(OUT / f"{name}-preview.jpg", quality=88)
    print("wrote", OUT / f"{name}.png")


if __name__ == "__main__":
    save(title(day(), rgb("#00536A"), rgb("#1E6F86"), rgb("#FFFFFF")), "luna-day")
    save(title(night(), rgb("#E6F7FD"), rgb("#84D2E8"), rgb("#000000")), "luna-night")
