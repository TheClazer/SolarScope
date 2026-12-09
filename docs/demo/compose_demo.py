"""Turns recorded frames + timeline into the final MP4: camera crop/zoom, cursor, click ripples, captions."""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FR, OUT = Path(sys.argv[1]), Path(sys.argv[2])
T = json.load(open(FR / "timeline.json"))
OW, OH, FPS, S = 1920, 1080, 30, 1.5            # output size, fps, grab scale
FONT = "C:/Windows/Fonts/"
f_title = ImageFont.truetype(FONT + "seguisb.ttf", 40)
f_sub = ImageFont.truetype(FONT + "segoeui.ttf", 26)
AMBER, INK, MUTED = (245, 158, 11), (28, 35, 51), (100, 106, 117)


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def interp(track, t):
    track = sorted(track, key=lambda k: k[0])
    if t <= track[0][0]:
        return track[0][1]
    for (t0, a), (t1, b) in zip(track, track[1:]):
        if t0 <= t <= t1:
            u = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1
            return [x + (y - x) * u for x, y in zip(a, b)]
    return track[-1][1]


frames = T["frames"]
times = np.array([f[0] for f in frames])


def frame_at(t):
    i = max(0, int(np.searchsorted(times, t, side="right")) - 1)
    return frames[i][1]


def arrow(scale):
    pts = [(0, 0), (0, 25), (6.5, 19), (11, 29), (15, 27.3), (10.6, 17.8), (19, 17.8)]
    return [(x * scale, y * scale) for x, y in pts]


def draw_cursor(img, x, y, z):
    s = 1.25 * max(1.0, z ** 0.5)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + px + 2, y + py + 3) for px, py in arrow(s)], fill=(0, 0, 0, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    d = ImageDraw.Draw(img)
    d.polygon([(x + px, y + py) for px, py in arrow(s)], fill=(255, 255, 255, 255), outline=INK, width=2)


def caption(img, title, sub, a):
    if a <= 0:
        return
    d = ImageDraw.Draw(img)
    tw = max(d.textlength(title, font=f_title), d.textlength(sub, font=f_sub))
    w, h = int(tw + 64), 112
    x, y = 56, OH - h - 52 + int((1 - a) * 18)
    card = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((x + 2, y + 6, x + w + 2, y + h + 6), 18, fill=(28, 35, 51, int(40 * a)))
    card = card.filter(ImageFilter.GaussianBlur(8))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((x, y, x + w, y + h), 18, fill=(255, 255, 255, int(244 * a)))
    cd.rounded_rectangle((x + 18, y + 24, x + 24, y + h - 24), 3, fill=AMBER + (int(255 * a),))
    cd.text((x + 40, y + 16), title, font=f_title, fill=INK + (int(255 * a),))
    cd.text((x + 41, y + 66), sub, font=f_sub, fill=MUTED + (int(255 * a),))
    img.alpha_composite(card)


ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                       "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)
n = int(T["vt"] * FPS)
cache = {}
for k in range(n):
    t = k / FPS
    fp = frame_at(t)
    if fp not in cache:
        cache.clear()
        cache[fp] = Image.open(fp).convert("RGB")
    src = cache[fp]
    cx, cy, cw, ch = interp(T["cam"], t)
    z = 1600 / cw
    img = src.crop((int(cx * S), int(cy * S), int((cx + cw) * S), int((cy + ch) * S))).resize((OW, OH), Image.LANCZOS)
    img = img.convert("RGBA")
    px, py = interp(T["cur"], t)
    ox, oy = (px - cx) / cw * OW, (py - cy) / ch * OH
    for c in T["clicks"]:                          # click ripple
        u = (t - c) / 0.55
        if 0 <= u <= 1:
            ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
            r = 10 + 46 * ease(u)
            ImageDraw.Draw(ov).ellipse((ox - r, oy - r, ox + r, oy + r), outline=AMBER + (int(230 * (1 - u)),), width=5)
            ImageDraw.Draw(ov).ellipse((ox - 12, oy - 12, ox + 12, oy + 12), fill=AMBER + (int(120 * (1 - u)),))
            img.alpha_composite(ov)
    draw_cursor(img, ox, oy, z)
    for t0, t1, title, sub in T["captions"]:
        a = min(1, (t - t0) / 0.3, (t1 - t) / 0.3)
        caption(img, title, sub, a)
    ff.stdin.write(img.convert("RGB").tobytes())
ff.stdin.close()
ff.wait()
print("wrote", OUT, f"{n / FPS:.1f} s")
