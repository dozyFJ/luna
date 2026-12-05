#!/usr/bin/env python3
"""LUNA boot splash frames (Plymouth script theme).

Outline plate (rounded square) fills with an ocean wave, the accent outline
traces round it, then "Luna / LINUX" fades in - like the wallpaper text.
usage: gen-splash.py <ocean.palette> <out-dir> [--gif preview.gif]
"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_DIR = Path("/usr/share/fonts/TTF")
SS = 2                      # supersampling
S = 440                     # frame size (px)
BOX = 300                   # plate size
RAD = 68                    # corner radius
STROKE = 5
FPS = 25
INTRO = 32                  # frames: fill + trace + reveal  (~1.3 s)
LOOP = 40                   # frames: idle wave, seamless       (1.6 s)
LEVEL = 0.27                # final water height (share of the plate)


def palette(path):
    p = {}
    for tok in open(path).read().split():
        if tok.startswith("night_") and "=" in tok:
            k, v = tok.split("=", 1)
            p[k[6:]] = v.strip('"').lstrip("#")
    return p


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def smooth(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def perimeter_points(x0, y0, size, r, n=720):
    """points round a rounded square, starting top-centre, clockwise"""
    pts, side = [], size - 2 * r
    segs = [("line", (x0 + size / 2, y0), (x0 + size - r, y0)),
            ("arc", (x0 + size - r, y0 + r), -90),
            ("line", (x0 + size, y0 + r), (x0 + size, y0 + size - r)),
            ("arc", (x0 + size - r, y0 + size - r), 0),
            ("line", (x0 + size - r, y0 + size), (x0 + r, y0 + size)),
            ("arc", (x0 + r, y0 + size - r), 90),
            ("line", (x0, y0 + size - r), (x0, y0 + r)),
            ("arc", (x0 + r, y0 + r), 180),
            ("line", (x0 + r, y0), (x0 + size / 2, y0))]
    lens = [(side / 2 if i in (0, 8) else side) if s[0] == "line" else math.pi * r / 2 for i, s in enumerate(segs)]
    total = sum(lens)
    for seg, ln in zip(segs, lens):
        k = max(2, int(n * ln / total))
        for j in range(k):
            u = j / k
            if seg[0] == "line":
                (ax, ay), (bx, by) = seg[1], seg[2]
                pts.append((ax + (bx - ax) * u, ay + (by - ay) * u))
            else:
                (cx, cy), a0 = seg[1], seg[2]
                a = math.radians(a0 + 90 * u)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append(segs[-1][2])
    return pts


def spaced(d, cx, y, text, font, track, fill):
    w = sum(font.getlength(c) for c in text) + track * (len(text) - 1)
    x = cx - w / 2
    for c in text:
        d.text((x, y), c, font=font, fill=fill)
        x += font.getlength(c) + track


def frame(p, phase, fill_p, trace_p, reveal):
    s, box, rad, st = S * SS, BOX * SS, RAD * SS, STROKE * SS
    x0 = y0 = (s - box) / 2
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    # plate: faint tint inside
    plate = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle((x0, y0, x0 + box, y0 + box), rad, fill=rgb(p["surface_container"]) + (150,))
    img.alpha_composite(plate)

    # water, clipped to the inside of the plate
    if fill_p > 0:
        inner = st * 0.5
        mask = Image.new("L", (s, s), 0)
        ImageDraw.Draw(mask).rounded_rectangle((x0 + inner, y0 + inner, x0 + box - inner, y0 + box - inner), rad - inner, fill=255)
        level = y0 + box - box * LEVEL * smooth(fill_p) * 1.0
        amp = box * (0.045 + 0.05 * (1 - smooth(fill_p)))
        xs = np.linspace(x0, x0 + box, 160)
        u = (xs - x0) / box * 2 - 1
        ys = level + amp * (np.sin(u * 4.0 - phase) + 0.3 * np.sin(u * 8.5 + phase * 2))
        poly = list(zip(xs, ys)) + [(x0 + box, y0 + box), (x0, y0 + box)]
        # vertical gradient: primary at the surface -> deep container
        top, bot = np.array(rgb(p["primary"]), float), np.array(rgb(p["primary_container"]), float)
        t = np.clip((np.arange(s)[:, None] - (level - amp)) / (y0 + box - level + amp), 0, 1)
        grad = (top * (1 - t[..., None]) + bot * t[..., None]) * np.ones((1, s, 1))
        wimg = Image.fromarray(grad.astype(np.uint8), "RGB").convert("RGBA")
        wmask = Image.new("L", (s, s), 0)
        ImageDraw.Draw(wmask).polygon(poly, fill=255)
        wmask = Image.fromarray((np.array(wmask, float) * np.array(mask, float) / 255 * 0.92).astype(np.uint8))
        wimg.putalpha(wmask)
        img.alpha_composite(wimg)
        # glint line on the wave crest
        crest = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(crest).line(list(zip(xs, ys)), fill=(255, 255, 255, 70), width=int(2 * SS))
        cm = np.array(crest.getchannel("A"), float) * np.array(mask, float) / 255
        crest.putalpha(Image.fromarray(cm.astype(np.uint8)))
        img.alpha_composite(crest)

    # outline: base + accent tracing round
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, y0, x0 + box, y0 + box), rad, outline=rgb(p["outline_variant"]) + (255,), width=st)
    if trace_p > 0:
        pts = perimeter_points(x0 + st / 2, y0 + st / 2, box - st, rad - st / 2)
        n = max(2, int(len(pts) * smooth(trace_p)))
        glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(glow).line(pts[:n], fill=rgb(p["primary"]) + (150,), width=st * 3, joint="curve")
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(st * 1.6)))
        d = ImageDraw.Draw(img)
        d.line(pts[:n], fill=rgb(p["primary"]) + (255,), width=st, joint="curve")

    # text, as on the wallpaper: big light "Luna", small tracked "LINUX"
    if reveal > 0:
        a = smooth(reveal)
        big = ImageFont.truetype(str(FONT_DIR / "Roboto-Light.ttf"), int(94 * SS))
        small = ImageFont.truetype(str(FONT_DIR / "Roboto-Regular.ttf"), int(19 * SS))
        lift = (1 - a) * 10 * SS
        txt = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt)
        cy = y0 + box * 0.36 + lift
        bb = big.getbbox("Luna")
        spaced(td, s / 2, cy - (bb[1] + bb[3]) / 2, "Luna", big, 2 * SS, (242, 247, 250, int(255 * a)))
        spaced(td, s / 2, cy + (bb[3] - bb[1]) / 2 + 6 * SS, "LINUX", small, 13 * SS, rgb(p["primary"]) + (int(240 * a),))
        img.alpha_composite(txt)

    return img.resize((S, S), Image.LANCZOS)


def main():
    p = palette(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    speed = 2 * math.pi / LOOP          # wave phase per frame: the loop is seamless
    frames = []
    for i in range(INTRO):
        t = i / FPS
        f = frame(p, i * speed, t / 0.55, (t - 0.12) / 0.6, (t - 0.62) / 0.5)
        f.save(out / f"intro-{i}.png", optimize=True); frames.append(f)
    for i in range(LOOP):
        f = frame(p, (INTRO + i) * speed, 1, 1, 1)
        f.save(out / f"loop-{i}.png", optimize=True); frames.append(f)
    bg = rgb(p["background"])
    (out / "colors").write_text(" ".join(f"{c / 255:.4f}" for c in bg) + "\n")
    if "--gif" in sys.argv:
        gif = sys.argv[sys.argv.index("--gif") + 1]
        flat = []
        for f in frames + frames[INTRO:] * 1:
            b = Image.new("RGB", f.size, bg); b.paste(f, (0, 0), f); flat.append(b)
        flat[0].save(gif, save_all=True, append_images=flat[1:], duration=int(1000 / FPS), loop=0)
    print(f"{INTRO} intro + {LOOP} loop frames -> {out}")


main()
