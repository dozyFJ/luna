#!/usr/bin/env python3
"""LUNA boot splash assets (Plymouth script theme), after the AOS launcher charging effect.

Full screen, accent-tinted background; two translucent liquid layers rise from the
bottom and drift in opposite directions, each with a thin glowing crest line;
"Luna / LINUX" fades in over the water. The motion itself is done by luna.script,
so only three images are needed:
  wave-a.png, wave-b.png  seamless wave tiles (2 periods of 1024 px, crest at y=CREST)
  text.png                the wordmark
usage: gen-splash.py <ocean.palette> <out-dir> [--gif preview.gif]
"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_DIR = Path("/usr/share/fonts/ttf-nunito")
PERIOD = 1024          # px; the script stretches it to the screen width
TILE_W = 2 * PERIOD
TILE_H = 1500
CREST = 80             # crest baseline inside the tile
AMP = 26


def palette(path):
    p = {}
    for tok in open(path).read().split():
        if tok.startswith("night_") and "=" in tok:
            k, v = tok.split("=", 1)
            p[k[6:]] = v.strip('"').lstrip("#")
        if tok.startswith("ACCENT_NIGHT="):
            p["accent"] = tok.split("=", 1)[1].strip('"').lstrip("#")
    return p


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def mix(a, b, t): return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def wave_tile(color, line_color, top_alpha, bottom_alpha, line_alpha, line_w, phase0, flip):
    """seamless tile: y(x) with integer harmonics of PERIOD, so the script can scroll it by one period"""
    x = np.arange(TILE_W)
    a = 2 * np.pi * x / PERIOD
    s = -1 if flip else 1
    y = CREST + AMP * np.sin(a + phase0) + AMP * 0.28 * np.sin(2 * a * s - phase0)
    yy = np.arange(TILE_H)[:, None]
    inside = yy >= y[None, :]
    # alpha: accent at the surface fading down (like AOS: accent -> transparent)
    depth = np.clip((yy - y[None, :]) / (TILE_H * 0.75), 0, 1)
    alpha = (top_alpha + (bottom_alpha - top_alpha) * depth) * inside
    # soft anti-aliased edge at the surface
    edge = np.clip(yy - y[None, :] + 0.5, 0, 1)
    alpha = alpha * edge
    img = np.zeros((TILE_H, TILE_W, 4), np.float32)
    img[..., :3] = color
    img[..., 3] = alpha * 255
    tile = Image.fromarray(img.astype(np.uint8), "RGBA")
    # crest line + glow
    ln = Image.new("RGBA", (TILE_W, TILE_H), (0, 0, 0, 0))
    pts = list(zip(x.tolist(), y.tolist()))
    ImageDraw.Draw(ln).line(pts, fill=line_color + (int(255 * line_alpha * 0.5),), width=line_w * 5)
    ln = ln.filter(ImageFilter.GaussianBlur(line_w * 2.2))
    ImageDraw.Draw(ln).line(pts, fill=line_color + (int(255 * line_alpha),), width=line_w)
    tile.alpha_composite(ln)
    return tile


def spaced(d, cx, y, text, font, track, fill):
    w = sum(font.getlength(c) for c in text) + track * (len(text) - 1)
    x = cx - w / 2
    for c in text:
        d.text((x, y), c, font=font, fill=fill); x += font.getlength(c) + track


def wordmark(p):
    big = ImageFont.truetype(str(FONT_DIR / "Nunito-Light.ttf"), 150)
    small = ImageFont.truetype(str(FONT_DIR / "Nunito-Regular.ttf"), 32)
    w, h = 760, 300
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bb = big.getbbox("Luna")
    yb = 40 - bb[1]
    ys = 40 + (bb[3] - bb[1]) + 26
    for layer, d_ in ((glow, ImageDraw.Draw(glow)), (img, ImageDraw.Draw(img))):
        a = 120 if layer is glow else 255
        spaced(d_, w / 2, yb, "Luna", big, 6, rgb("F2F7FA") + (a,))
        spaced(d_, w / 2, ys, "LINUX", small, 22, rgb(p["accent"]) + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    glow.alpha_composite(img)
    return glow


def colours(p):
    accent = rgb(p["accent"]); bg = rgb(p["background"])
    top = mix(bg, rgb(p["primary_container"]), 0.18)
    bottom = mix(bg, rgb(p["primary_container"]), 0.55)
    return accent, top, bottom


def preview(out, p, a_img, b_img, t_img, gif, W=960, H=600, fps=25, secs=6.5):
    """same maths as luna.script, rendered to a GIF"""
    accent, top, bottom = colours(p)
    grad = np.linspace(0, 1, H)[:, None, None]
    bgarr = (np.array(top) * (1 - grad) + np.array(bottom) * grad) * np.ones((1, W, 1))
    bgimg = Image.fromarray(bgarr.astype(np.uint8), "RGB").convert("RGBA")
    sx = W / PERIOD
    A = a_img.resize((int(TILE_W * sx), TILE_H)); B = b_img.resize((int(TILE_W * sx), TILE_H))
    T = t_img.resize((int(t_img.width * 0.62), int(t_img.height * 0.62)))
    frames = []
    for i in range(int(secs * fps)):
        t = i / fps
        r = min(t / 2.2, 1); e = 1 - (1 - r) ** 3
        surge = math.sin(r * math.pi) * 0.03
        base = H - H * (0.46 + surge) * e
        ph = (t / 4.8) % 1
        f = bgimg.copy()
        f.alpha_composite(A, (int(-ph * W), int(base - 7 * e - CREST)))
        f.alpha_composite(B, (int(-W + ph * W), int(base + 4 * e - CREST)))
        rv = min(max((t - 0.9) / 0.7, 0), 1); rv = rv * rv * (3 - 2 * rv)
        if rv > 0:
            tt = T.copy(); tt.putalpha(tt.getchannel("A").point(lambda v: int(v * rv)))
            f.alpha_composite(tt, (W // 2 - T.width // 2, int(H * 0.36 - T.height / 2 + (1 - rv) * 14)))
        frames.append(f.convert("RGB"))
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=int(1000 / fps), loop=0)
    frames[-1].save(str(gif).rsplit(".", 1)[0] + "-last.png")


def main():
    p = palette(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("intro-*.png")) + list(out.glob("loop-*.png")):
        old.unlink()
    accent, top, bottom = colours(p)
    text_c = rgb(p["on_surface"])
    a = wave_tile(accent, accent, 0.30, 0.05, 0.85, 3, 0.0, False)
    b = wave_tile(accent, text_c, 0.40, 0.10, 0.45, 2, 1.9, True)
    t = wordmark(p)
    a.save(out / "wave-a.png", optimize=True); b.save(out / "wave-b.png", optimize=True); t.save(out / "text.png", optimize=True)
    (out / "colors").write_text(" ".join(f"{c / 255:.4f}" for c in top + bottom) + "\n")
    if "--gif" in sys.argv:
        preview(out, p, a, b, t, sys.argv[sys.argv.index("--gif") + 1])
    print("splash assets ->", out, "| bg", top, bottom)


main()
