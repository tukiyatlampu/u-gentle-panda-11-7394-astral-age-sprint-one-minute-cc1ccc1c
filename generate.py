#!/usr/bin/env python3
"""ASTRAL AGE - One Minute of Star Magic.

Original 48-second vertical pilot for an 80s New Age space-magic fantasy
series. Every pixel and every note is generated here: eight painted shots
(Pillow) of a hooded traveller crossing a chrome-and-nebula cosmos, slow
zooms, rising star-dust, crossfades, and a synthesized pad-and-bell score
(Python standard library). ffmpeg only encodes the result.

Usage:  python3 generate.py            # writes video.mp4 + keyframes.jpg
Needs:  Pillow, ffmpeg/ffprobe on PATH. Fonts are bundled in fonts/.
"""
import math
import os
import random
import struct
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 900, 1600                 # painted at 900x1600, encoded 720x1280
FPS, SHOT_SECONDS, SHOTS = 15, 6, 8
DURATION = SHOT_SECONDS * SHOTS  # 48 s; sheet samples land mid-shot

SERIF = os.path.join(HERE, "fonts", "LiberationSerif-Bold.ttf")
SANS = os.path.join(HERE, "fonts", "DejaVuSans-Bold.ttf")

INK = (16, 10, 38)
GOLD = (255, 205, 110)
PALE_GOLD = (255, 236, 190)
CYAN = (110, 240, 255)
TEAL = (40, 220, 200)
MAGENTA = (255, 110, 220)
VIOLET = (150, 110, 255)


def font(path, size):
    return ImageFont.truetype(path, size)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(top, mid, bottom):
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        c = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, bottom, t * 2 - 1)
        for x in range(0, W, 4):
            for dx in range(4):
                px[x + dx, y] = c
    return img


def nebula(img, blobs, blur=90):
    """Soft coloured gas: blurred translucent discs composited as light."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for cx, cy, r, color, alpha in blobs:
        d.ellipse([cx - r, cy - r * 0.72, cx + r, cy + r * 0.72],
                  fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"),
              (0, 0))
    return img


def stars(img, seed, count=420, bright=255, ymax=H):
    rng = random.Random(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(count):
        x, y = rng.uniform(0, W), rng.uniform(0, ymax)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        a = rng.randint(90, bright)
        tint = rng.choice([(255, 255, 255), (200, 235, 255),
                           (255, 230, 190), (255, 200, 240)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=tint + (a,))
        if r == 3:  # four-point sparkle on the brightest
            d.line([x - 11, y, x + 11, y], fill=tint + (120,), width=2)
            d.line([x, y - 11, x, y + 11], fill=tint + (120,), width=2)
    return img


def glow_disc(img, cx, cy, r, color, alpha=150, blur=42):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r],
                                  fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def planet(img, cx, cy, r, top, mid, bottom, band=None):
    """Gradient sphere with soft bands, terminator shade and a rim light."""
    sphere = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
    px = sphere.load()
    for y in range(2 * r):
        t = y / (2 * r - 1)
        c = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, bottom, t * 2 - 1)
        if band and abs(t - 0.58) < 0.07:
            c = lerp(c, band, 0.55)
        if band and abs(t - 0.34) < 0.045:
            c = lerp(c, band, 0.35)
        for x in range(2 * r):
            dx, dy = (x - r) / r, (y - r) / r
            if dx * dx + dy * dy <= 1.0:
                shade = 0.62 + 0.38 * max(0.0, 1 - (dx + 0.55) ** 2)
                px[x, y] = tuple(int(v * shade) for v in c) + (255,)
    img.paste(sphere, (cx - r, cy - r), sphere)
    d = ImageDraw.Draw(img, "RGBA")
    d.arc([cx - r, cy - r, cx + r, cy + r], start=95, end=265,
          fill=(190, 245, 255, 200), width=5)
    return img


def chrome_ring(img, cx, cy, rx, ry, tilt=-14, width=16):
    """Elliptical chrome ring: dark body, bright top edge, cyan under-glow."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    box = [cx - rx, cy - ry, cx + rx, cy + ry]
    d.ellipse(box, outline=(70, 90, 140, 255), width=width)
    d.arc(box, start=180, end=360, fill=(235, 248, 255, 255), width=width // 2)
    d.arc(box, start=0, end=180, fill=(120, 220, 255, 220), width=width // 3)
    d.ellipse([cx - rx - 26, cy - ry - 10, cx + rx + 26, cy + ry + 10],
              outline=(255, 205, 110, 160), width=3)
    layer = layer.rotate(tilt, resample=Image.BICUBIC, center=(cx, cy))
    glow = layer.filter(ImageFilter.GaussianBlur(14))
    out = Image.alpha_composite(img.convert("RGBA"), glow)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def sigil(img, cx, cy, r, color=GOLD, teeth=24, inner="triangle"):
    """Glowing magic circle: rings, tick teeth, inner geometry, rune dots."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rr, wd in [(r, 6), (r * 0.86, 3), (r * 0.62, 4)]:
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=color + (235,), width=wd)
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        long = i % 3 == 0
        r1 = r * (0.86 if long else 0.92)
        d.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                cx + r * math.cos(a), cy + r * math.sin(a)],
               fill=color + (235,), width=5 if long else 3)
    if inner == "triangle":
        pts = [(cx + r * 0.62 * math.cos(-math.pi / 2 + i * 2 * math.pi / 3),
                cy + r * 0.62 * math.sin(-math.pi / 2 + i * 2 * math.pi / 3))
               for i in range(3)]
        d.polygon(pts, outline=color + (235,), width=5)
        pts2 = [(cx + r * 0.62 * math.cos(math.pi / 2 + i * 2 * math.pi / 3),
                 cy + r * 0.62 * math.sin(math.pi / 2 + i * 2 * math.pi / 3))
                for i in range(3)]
        d.polygon(pts2, outline=color + (170,), width=3)
    elif inner == "square":
        for k in range(2):
            base = k * math.pi / 4
            pts = [(cx + r * 0.62 * math.cos(base + i * math.pi / 2),
                    cy + r * 0.62 * math.sin(base + i * math.pi / 2))
                   for i in range(4)]
            d.polygon(pts, outline=color + (220,), width=4)
    rng = random.Random(int(cx + cy + r))
    for _ in range(36):
        a = rng.uniform(0, 2 * math.pi)
        rr = r * rng.uniform(0.68, 0.82)
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=color + (255,))
    glow = layer.filter(ImageFilter.GaussianBlur(16))
    out = Image.alpha_composite(img.convert("RGBA"), glow)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def crystal(img, cx, base_y, height, width, color, lean=0):
    d = ImageDraw.Draw(img, "RGBA")
    tip = (cx + lean, base_y - height)
    left = (cx - width, base_y)
    right = (cx + width, base_y)
    mid = (cx + lean * 0.3, base_y - height * 0.35)
    d.polygon([tip, mid, left], fill=lerp(color, (255, 255, 255), 0.45) + (235,))
    d.polygon([tip, right, mid], fill=color + (235,))
    d.line([tip, mid], fill=(255, 255, 255, 220), width=3)
    return img


def ridge(img, base_y, amp, color, seed, alpha=255):
    rng = random.Random(seed)
    pts = [(-40, H + 40)]
    x = -40
    while x < W + 40:
        pts.append((x, base_y - rng.uniform(0, amp)))
        x += rng.uniform(70, 150)
    pts.append((W + 40, H + 40))
    ImageDraw.Draw(img, "RGBA").polygon(pts, fill=color + (alpha,))
    return img


def traveller(img, cx, base_y, height, staff=True, raised=False,
              face=False, flip=1):
    """The hooded traveller: indigo cloak, gold trim, teal scarf, orb staff.

    Same silhouette in every shot so the lead reads instantly, from the
    opening hook to the final reveal (face=True lowers the hood).
    """
    h = height
    head_r = h * 0.115
    head_cy = base_y - h + head_r * 1.15
    shoulder_y = head_cy + head_r * 1.25
    hem_half = h * 0.30
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # signature: a broken gold crescent halo behind the hood, gap upper-right
    hr = head_r * 2.05
    d.arc([cx - hr, head_cy - hr, cx + hr, head_cy + hr],
          start=-38, end=292, fill=GOLD + (255,),
          width=max(5, int(h * 0.02)))
    d.arc([cx - hr * 0.82, head_cy - hr * 0.82,
           cx + hr * 0.82, head_cy + hr * 0.82],
          start=-30, end=284, fill=(255, 238, 196, 200),
          width=max(2, int(h * 0.007)))
    for a_deg in (-38, 292):  # star studs at the broken ends
        a = math.radians(a_deg)
        sx, sy = cx + hr * math.cos(a), head_cy + hr * math.sin(a)
        sr = max(4, int(h * 0.016))
        d.polygon([(sx, sy - sr), (sx + sr * 0.4, sy), (sx, sy + sr),
                   (sx - sr * 0.4, sy)], fill=(255, 244, 210, 255))

    # flowing cloak: two bezier-ish sweeps from shoulders to a wide hem
    left, right = [], []
    for i in range(21):
        t = i / 20
        y = shoulder_y + (base_y - shoulder_y) * t
        spread = h * 0.13 + (hem_half - h * 0.13) * (t ** 1.35)
        sway = math.sin(t * 2.6) * h * 0.02 * flip
        left.append((cx - spread + sway, y))
        right.append((cx + spread + sway, y))
    cloak = left + [(cx + hem_half * 0.55, base_y + h * 0.012),
                    (cx, base_y - h * 0.015),
                    (cx - hem_half * 0.55, base_y + h * 0.012)] + right[::-1]
    # cyan rim light: same cloak nudged toward the light, drawn behind
    rim = [(x - h * 0.014, y - h * 0.006) for x, y in cloak]
    d.polygon(rim, fill=(90, 225, 255, 190))
    d.polygon(cloak, fill=(26, 18, 64, 255))
    # inner robe panel and gold centre trim
    panel = [(cx - h * 0.075, shoulder_y + h * 0.05),
             (cx + h * 0.075, shoulder_y + h * 0.05),
             (cx + h * 0.16, base_y - h * 0.01),
             (cx - h * 0.16, base_y - h * 0.01)]
    d.polygon(panel, fill=(38, 30, 96, 255))
    d.line([(cx, shoulder_y + h * 0.04), (cx, base_y - h * 0.02)],
           fill=GOLD + (255,), width=max(3, int(h * 0.012)))
    # hem band with star dots
    d.line(left[-6:] + [(cx, base_y - h * 0.015)] + right[-6:][::-1],
           fill=GOLD + (230,), width=max(3, int(h * 0.014)))
    rng = random.Random(7)
    for _ in range(26):
        t = rng.uniform(0.25, 0.97)
        spread = h * 0.13 + (hem_half - h * 0.13) * (t ** 1.35)
        x = cx + rng.uniform(-0.85, 0.85) * spread
        y = shoulder_y + (base_y - shoulder_y) * t
        r = max(2, int(h * 0.008))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(210, 235, 255, 200))
    # belt + glowing gem
    belt_y = shoulder_y + h * 0.30
    d.line([(cx - h * 0.145, belt_y), (cx + h * 0.145, belt_y)],
           fill=GOLD + (255,), width=max(4, int(h * 0.02)))
    gr = h * 0.032
    d.polygon([(cx, belt_y - gr), (cx + gr * 0.7, belt_y),
               (cx, belt_y + gr), (cx - gr * 0.7, belt_y)],
              fill=CYAN + (255,))
    # teal scarf streaming sideways
    scarf = []
    for i in range(15):
        t = i / 14
        scarf.append((cx + flip * (h * 0.08 + t * h * 0.34),
                      shoulder_y + h * 0.03 + math.sin(t * 5.2) * h * 0.035
                      + t * h * 0.10))
    d.line(scarf, fill=TEAL + (255,), width=max(6, int(h * 0.045)))
    d.line(scarf, fill=(190, 255, 245, 255), width=max(2, int(h * 0.014)))

    if face:
        # hood lowered: hair, warm face, circlet with the same cyan gem
        d.ellipse([cx - head_r * 1.25, head_cy - head_r * 1.5,
                   cx + head_r * 1.25, head_cy + head_r * 1.9],
                  fill=(40, 22, 70, 255))
        d.ellipse([cx - head_r * 0.82, head_cy - head_r * 1.05,
                   cx + head_r * 0.82, head_cy + head_r * 1.05],
                  fill=(246, 196, 160, 255))
        d.pieslice([cx - head_r * 0.95, head_cy - head_r * 1.35,
                    cx + head_r * 0.95, head_cy + head_r * 0.55],
                   start=180, end=360, fill=(52, 28, 88, 255))
        for s in (-1, 1):
            ex = cx + s * head_r * 0.36
            d.ellipse([ex - head_r * 0.13, head_cy - head_r * 0.08,
                       ex + head_r * 0.13, head_cy + head_r * 0.16],
                      fill=(30, 220, 235, 255))
        d.arc([cx - head_r * 0.3, head_cy + head_r * 0.28,
               cx + head_r * 0.3, head_cy + head_r * 0.72],
              start=15, end=165, fill=(150, 80, 70, 255),
              width=max(3, int(h * 0.01)))
        d.arc([cx - head_r * 0.95, head_cy - head_r * 1.15,
               cx + head_r * 0.95, head_cy + head_r * 0.35],
              start=195, end=345, fill=GOLD + (255,),
              width=max(4, int(h * 0.016)))
        d.polygon([(cx, head_cy - head_r * 1.02),
                   (cx + head_r * 0.2, head_cy - head_r * 0.72),
                   (cx, head_cy - head_r * 0.42),
                   (cx - head_r * 0.2, head_cy - head_r * 0.72)],
                  fill=CYAN + (255,))
    else:
        # pointed hood, shadowed face, two glowing eyes
        hood = [(cx, head_cy - head_r * 1.85),
                (cx + head_r * 1.18, head_cy + head_r * 0.55),
                (cx + head_r * 0.72, shoulder_y + h * 0.06),
                (cx - head_r * 0.72, shoulder_y + h * 0.06),
                (cx - head_r * 1.18, head_cy + head_r * 0.55)]
        d.polygon([(x - h * 0.012, y) for x, y in hood],
                  fill=(90, 225, 255, 190))
        d.polygon(hood, fill=(30, 20, 72, 255))
        d.ellipse([cx - head_r * 0.78, head_cy - head_r * 0.95,
                   cx + head_r * 0.78, head_cy + head_r * 1.0],
                  fill=(8, 6, 26, 255))
        d.arc([cx - head_r * 0.92, head_cy - head_r * 1.1,
               cx + head_r * 0.92, head_cy + head_r * 1.05],
              start=150, end=390, fill=GOLD + (255,),
              width=max(3, int(h * 0.013)))
        for s in (-1, 1):
            ex = cx + s * head_r * 0.34
            er = head_r * 0.13
            d.ellipse([ex - er, head_cy - er * 0.7, ex + er, head_cy + er * 0.7],
                      fill=(140, 245, 255, 255))

    orb = None
    if staff:
        sx = cx + flip * h * 0.30
        top_y = base_y - h * (1.22 if raised else 0.98)
        bot_y = base_y - h * 0.02
        d.line([(sx, bot_y), (sx + flip * h * 0.03, top_y)],
               fill=(120, 84, 44, 255), width=max(5, int(h * 0.02)))
        d.line([(sx, bot_y), (sx + flip * h * 0.03, top_y)],
               fill=(210, 160, 90, 255), width=max(2, int(h * 0.007)))
        orb = (sx + flip * h * 0.03, top_y - h * 0.045, h * 0.052)
        # arm reaching to the staff
        hand_y = shoulder_y + h * (0.02 if raised else 0.24)
        d.line([(cx + flip * h * 0.10, shoulder_y + h * 0.10),
                (sx, hand_y)], fill=(26, 18, 64, 255),
               width=max(8, int(h * 0.055)))
    out = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    if orb:
        ox, oy, orr = orb
        out = glow_disc(out, ox, oy, orr * 3.4, CYAN, alpha=170, blur=30)
        d2 = ImageDraw.Draw(out, "RGBA")
        d2.ellipse([ox - orr, oy - orr, ox + orr, oy + orr],
                   fill=(220, 252, 255, 255))
        d2.ellipse([ox - orr * 0.45, oy - orr * 0.45,
                    ox + orr * 0.45, oy + orr * 0.45],
                   fill=(90, 220, 255, 255))
        out = sigil(out, ox, oy, orr * 2.1, color=CYAN, teeth=12,
                    inner="square")
    return out


def spaced_text(img, center_x, y, text, fnt, fill, spacing=10,
                shadow=(6, 4, 24)):
    d = ImageDraw.Draw(img, "RGBA")
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = center_x - total / 2
    for ch, wch in zip(text, widths):
        if shadow:
            d.text((x + 3, y + 4), ch, font=fnt, fill=shadow + (220,))
        d.text((x, y), ch, font=fnt, fill=fill + (255,))
        x += wch + spacing
    return total


def chrome_title(img, center_x, y, text, size, spacing=14):
    """Chrome-gradient display lettering with a gold keyline."""
    fnt = font(SERIF, size)
    probe = ImageDraw.Draw(img)
    widths = [probe.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + spacing * (len(text) - 1))
    mask = Image.new("L", (total + 24, size + 40), 0)
    md = ImageDraw.Draw(mask)
    x = 12
    for ch, wch in zip(text, widths):
        md.text((x, 8), ch, font=fnt, fill=255)
        x += wch + spacing
    grad = Image.new("RGB", mask.size)
    gp = grad.load()
    stops = [(255, 255, 255), (170, 225, 255), (70, 90, 180),
             (255, 214, 130), (255, 250, 230)]
    for yy in range(mask.height):
        t = yy / (mask.height - 1) * (len(stops) - 1)
        i = min(int(t), len(stops) - 2)
        c = lerp(stops[i], stops[i + 1], t - i)
        for xx in range(mask.width):
            gp[xx, yy] = c
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow.paste(Image.new("RGB", mask.size, (120, 200, 255)),
               (int(center_x - total / 2), y), mask)
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    out = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    out.paste(grad, (int(center_x - total / 2), y), mask)
    return out


def caption(img, text, y=1470):
    spaced_text(img, W // 2, y, text, font(SANS, 34), PALE_GOLD, spacing=9)
    d = ImageDraw.Draw(img, "RGBA")
    d.line([(W // 2 - 190, y + 58), (W // 2 + 190, y + 58)],
           fill=GOLD + (200,), width=3)
    d.polygon([(W // 2, y + 48), (W // 2 + 11, y + 58),
               (W // 2, y + 68), (W // 2 - 11, y + 58)], fill=GOLD + (255,))
    return img


def vignette(img, strength=120):
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([-W * 0.35, -H * 0.22, W * 1.35, H * 1.22],
                                 fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(180))
    dark = Image.new("RGB", (W, H), (4, 2, 16))
    return Image.composite(img, Image.blend(img, dark, strength / 255), mask)


# ---------------------------------------------------------------- eight shots
def shot1_opening():
    img = vertical_gradient((10, 6, 44), (44, 16, 96), (8, 30, 66))
    img = nebula(img, [(180, 300, 340, (120, 60, 220), 120),
                       (740, 520, 320, (20, 170, 220), 110),
                       (450, 980, 380, (220, 70, 180), 70)])
    img = stars(img, 11, 520)
    img = glow_disc(img, 450, 420, 330, (90, 160, 255), alpha=110)
    img = planet(img, 450, 420, 225, (190, 240, 255), (70, 130, 230),
                 (30, 40, 140), band=(255, 190, 220))
    img = chrome_ring(img, 450, 420, 400, 105)
    img = sigil(img, 450, 420, 292, color=(255, 220, 150), teeth=36)
    img = ridge(img, 1180, 120, (24, 16, 64), 3)
    img = ridge(img, 1300, 90, (12, 8, 40), 4)
    for cx, hh, ww, col in [(90, 260, 42, (90, 200, 255)),
                            (810, 320, 50, (180, 120, 255)),
                            (720, 190, 34, (255, 150, 220))]:
        img = crystal(img, cx, 1340, hh, ww, col, lean=14)
    img = traveller(img, 450, 1265, 560)
    img = chrome_title(img, W // 2, 1312, "ASTRAL AGE", 94, spacing=12)
    spaced_text(img, W // 2, 1452, "ONE MINUTE OF STAR MAGIC",
                font(SANS, 33), PALE_GOLD, spacing=8)
    return vignette(img)


def shot2_causeway():
    img = vertical_gradient((16, 8, 58), (90, 30, 120), (14, 60, 96))
    img = nebula(img, [(150, 420, 330, (255, 90, 190), 100),
                       (760, 300, 300, (60, 200, 255), 110),
                       (450, 760, 360, (130, 80, 255), 80)])
    img = stars(img, 22, 560)
    img = glow_disc(img, 235, 330, 150, (255, 210, 235), alpha=120)
    img = planet(img, 235, 330, 108, (255, 240, 250), (240, 150, 215),
                 (140, 60, 150))
    img = planet(img, 680, 235, 62, (220, 250, 255), (110, 200, 240),
                 (40, 80, 170))
    img = chrome_ring(img, 680, 235, 128, 34, tilt=16, width=9)
    # crystal causeway in perspective
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(120, H), (392, 880), (508, 880), (780, H)],
              fill=(30, 26, 84, 255))
    for i in range(9):
        t = i / 8
        y = 900 + (H - 900) * (t ** 1.7)
        half = 58 + 320 * (t ** 1.7)
        d.line([(450 - half, y), (450 + half, y)],
               fill=CYAN + (200,), width=3 + int(6 * t))
    d.line([(120, H), (392, 880)], fill=GOLD + (255,), width=6)
    d.line([(780, H), (508, 880)], fill=GOLD + (255,), width=6)
    img = glow_disc(img, 450, 880, 130, (160, 240, 255), alpha=150)
    for cx, by, hh in [(110, 1230, 340), (205, 1080, 230), (800, 1260, 380),
                        (700, 1060, 210), (70, 1420, 300), (845, 1450, 320)]:
        img = crystal(img, cx, by, hh, 44, (110, 210, 255), lean=-12)
    img = traveller(img, 450, 1245, 430, flip=-1)
    return caption(vignette(img), "I · THE CRYSTAL CAUSEWAY")


def shot3_gate():
    img = vertical_gradient((8, 10, 50), (30, 20, 100), (6, 44, 80))
    img = nebula(img, [(450, 620, 420, (70, 90, 255), 110),
                       (120, 1150, 300, (20, 200, 210), 80),
                       (790, 180, 280, (200, 80, 230), 90)])
    img = stars(img, 33, 480)
    img = glow_disc(img, 450, 620, 360, (120, 220, 255), alpha=140)
    # portal heart: radial dawn inside the ring
    portal = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(portal)
    for r in range(300, 0, -12):
        t = 1 - r / 300
        c = lerp((40, 60, 200), (255, 240, 210), t ** 1.6)
        pd.ellipse([450 - r, 620 - r, 450 + r, 620 + r], fill=c + (255,))
    img = Image.alpha_composite(img.convert("RGBA"), portal).convert("RGB")
    img = sigil(img, 450, 620, 352, color=GOLD, teeth=40)
    img = sigil(img, 450, 620, 250, color=CYAN, teeth=24, inner="square")
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(5)
    for _ in range(16):  # floating chrome shards
        x, y = rng.uniform(60, 840), rng.uniform(150, 1250)
        s = rng.uniform(16, 46)
        if math.hypot(x - 450, y - 620) < 400:
            continue
        d.polygon([(x, y - s), (x + s * 0.4, y), (x, y + s), (x - s * 0.4, y)],
                  fill=(190, 225, 255, 220))
    img = ridge(img, 1330, 80, (10, 8, 38), 6)
    img = traveller(img, 450, 1405, 470)
    return caption(vignette(img), "II · THE SIGIL GATE")


def shot4_serpent():
    img = vertical_gradient((6, 16, 54), (24, 60, 110), (10, 24, 70))
    img = nebula(img, [(700, 380, 340, (30, 210, 220), 105),
                       (160, 820, 330, (110, 70, 240), 100),
                       (520, 1200, 320, (255, 100, 190), 60)])
    img = stars(img, 44, 620)
    img = planet(img, 150, 250, 74, (230, 250, 255), (130, 190, 245),
                 (50, 80, 180))
    # the star serpent: a tapering luminous body along a sine path
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    path = []
    for i in range(121):
        t = i / 120
        x = -50 + t * 845
        y = 660 - 300 * math.sin(t * math.pi * 1.55) - t * 90
        path.append((x, y, t))
    for x, y, t in path:
        r = 16 + 62 * math.sin(math.pi * min(1.0, t * 1.12)) ** 0.8
        c = lerp((60, 220, 235), (190, 130, 255), t)
        bd.ellipse([x - r, y - r * 0.82, x + r, y + r * 0.82],
                   fill=c + (235,))
    for x, y, t in path[::4]:  # belly light
        r = 10 + 40 * math.sin(math.pi * min(1.0, t * 1.12)) ** 0.8
        bd.ellipse([x - r, y + r * 0.18, x + r, y + r * 0.95],
                   fill=(235, 252, 255, 150))
    glow = body.filter(ImageFilter.GaussianBlur(26))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    img = Image.alpha_composite(img.convert("RGBA"), body).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    hx, hy, _ = path[-6]
    for k in range(5):  # fin crest
        a = -2.4 + k * 0.42
        d.polygon([(hx, hy - 30),
                   (hx + 150 * math.cos(a), hy - 30 + 150 * math.sin(a)),
                   (hx + 44, hy - 6)], fill=(255, 190, 240, 200))
    d.ellipse([hx - 16, hy - 52, hx + 20, hy - 16], fill=(255, 255, 255, 255))
    d.ellipse([hx - 6, hy - 44, hx + 12, hy - 24], fill=(20, 30, 90, 255))
    rng = random.Random(9)
    for x, y, t in path[::3]:  # stars riding its back
        sx, sy = x + rng.uniform(-30, 30), y - rng.uniform(30, 78)
        d.ellipse([sx - 4, sy - 4, sx + 4, sy + 4], fill=(255, 255, 255, 255))
    img = ridge(img, 1260, 150, (14, 14, 52), 8)
    img = ridge(img, 1400, 90, (8, 8, 34), 9)
    img = traveller(img, 285, 1385, 465, raised=True)
    return caption(vignette(img), "III · THE STAR SERPENT")


def shot5_temple():
    img = vertical_gradient((20, 10, 66), (110, 44, 130), (16, 70, 110))
    img = nebula(img, [(450, 420, 400, (255, 140, 120), 85),
                       (130, 900, 300, (80, 200, 255), 90),
                       (780, 980, 300, (190, 100, 255), 90)])
    img = stars(img, 55, 460)
    img = glow_disc(img, 450, 470, 300, (255, 205, 140), alpha=130)
    img = planet(img, 450, 430, 150, (255, 244, 220), (255, 180, 140),
                 (170, 80, 140), band=(255, 230, 190))
    d = ImageDraw.Draw(img, "RGBA")
    # floating temple island: stepped pyramid, obelisks, light falls
    cx, top = 450, 700
    for i in range(5):
        half = 120 + i * 62
        y = top + i * 62
        d.polygon([(cx - half, y + 62), (cx - half + 46, y),
                   (cx + half - 46, y), (cx + half, y + 62)],
                  fill=lerp((168, 132, 222), (86, 64, 152), i / 4) + (255,))
        d.line([(cx - half + 46, y), (cx + half - 46, y)],
               fill=GOLD + (220,), width=4)
    d.polygon([(cx - 70, top), (cx, top - 190), (cx + 70, top)],
              fill=(140, 110, 210, 255))
    d.polygon([(cx, top - 190), (cx + 70, top), (cx, top)],
              fill=(90, 66, 160, 255))
    img = glow_disc(img, cx, top - 215, 46, GOLD, alpha=200, blur=22)
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(cx, top - 258), (cx + 20, top - 215), (cx, top - 172),
               (cx - 20, top - 215)], fill=(255, 240, 200, 255))
    for sx in (150, 750):
        d.polygon([(sx - 34, 1080), (sx, 760), (sx + 34, 1080)],
                  fill=(70, 54, 130, 255))
        d.line([(sx, 760), (sx, 1080)], fill=CYAN + (230,), width=4)
        img = glow_disc(img, sx, 740, 34, CYAN, alpha=190, blur=18)
        d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(cx - 330, 1030), (cx + 330, 1030), (cx, 1240)],
              fill=(52, 40, 104, 255))
    for fx in (300, 450, 600):  # falls of light off the island edge
        for k in range(26):
            y = 1030 + k * 13
            a = int(205 * (1 - k / 26))
            d.line([(fx - 16, y), (fx + 16, y)], fill=(150, 240, 255, a),
                   width=5)
    img = sigil(img, 450, 1120, 105, color=GOLD, teeth=18, inner="square")
    img = traveller(img, 450, 1408, 400, flip=-1)
    return caption(vignette(img), "IV · THE FLOATING TEMPLE")


def shot6_ribbon():
    img = vertical_gradient((8, 6, 48), (52, 18, 110), (8, 40, 84))
    img = nebula(img, [(450, 560, 430, (150, 80, 255), 110),
                       (140, 1250, 300, (30, 210, 230), 85),
                       (780, 150, 280, (255, 110, 210), 85)])
    img = stars(img, 66, 640)
    # spiral galaxy of gold and cyan dust
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(12)
    for arm in range(3):
        for i in range(340):
            t = i / 340
            a = arm * 2 * math.pi / 3 + t * 4.6
            r = 26 + t * 360
            x = 450 + r * math.cos(a) + rng.uniform(-14, 14) * t
            y = 560 + r * 0.78 * math.sin(a) + rng.uniform(-14, 14) * t
            s = 2.6 + 6.5 * (1 - t) * rng.random()
            c = rng.choice([GOLD, CYAN, (255, 255, 255), MAGENTA])
            d.ellipse([x - s, y - s, x + s, y + s], fill=c + (225,))
    img = glow_disc(img, 450, 560, 120, (255, 240, 210), alpha=200, blur=36)
    # ribbon of light the traveller rides, sweeping corner to corner
    ribbon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ribbon)
    pts = []
    for i in range(101):
        t = i / 100
        x = -40 + t * 980
        y = 1330 - 560 * t + 130 * math.sin(t * math.pi * 1.3)
        pts.append((x, y))
    for width, color, alpha in [(64, (90, 200, 255), 90),
                                (34, (150, 240, 255), 150),
                                (13, (255, 255, 255), 235)]:
        rd.line(pts, fill=color + (alpha,), width=width, joint="curve")
    img = Image.alpha_composite(
        img.convert("RGBA"),
        ribbon.filter(ImageFilter.GaussianBlur(6))).convert("RGB")
    img = traveller(img, 470, 1135, 470, raised=True)
    return caption(vignette(img), "V · THE RIBBON OF STARS")


def shot7_eclipse():
    img = vertical_gradient((6, 4, 36), (36, 12, 84), (6, 26, 60))
    img = nebula(img, [(450, 600, 440, (200, 90, 60), 80),
                       (120, 1300, 300, (70, 60, 220), 90),
                       (800, 1250, 300, (30, 180, 220), 80)])
    img = stars(img, 77, 520)
    img = glow_disc(img, 450, 580, 380, (255, 180, 90), alpha=170, blur=60)
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(48):  # corona rays
        a = 2 * math.pi * i / 48
        r1, r2 = 238, 238 + (150 if i % 2 == 0 else 84)
        d.line([450 + r1 * math.cos(a), 580 + r1 * math.sin(a),
                450 + r2 * math.cos(a), 580 + r2 * math.sin(a)],
               fill=(255, 205, 120, 190), width=7 if i % 2 == 0 else 4)
    d.ellipse([450 - 232, 580 - 232, 450 + 232, 580 + 232],
              fill=(8, 6, 26, 255))
    d.ellipse([450 - 232, 580 - 232, 450 + 232, 580 + 232],
              outline=(255, 226, 160, 255), width=9)
    img = sigil(img, 450, 580, 330, color=GOLD, teeth=48)
    img = ridge(img, 1290, 110, (12, 9, 42), 13)
    img = ridge(img, 1400, 80, (7, 6, 30), 14)
    # beam from the raised orb to the eclipse heart
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    bd.line([(588, 838), (462, 600)], fill=(170, 245, 255, 215), width=24)
    bd.line([(588, 838), (462, 600)], fill=(255, 255, 255, 255), width=9)
    img = Image.alpha_composite(
        img.convert("RGBA"),
        beam.filter(ImageFilter.GaussianBlur(5))).convert("RGB")
    img = traveller(img, 450, 1415, 540, raised=True)
    return caption(vignette(img), "VI · THE ECLIPSE CROWN")


def shot8_payoff():
    img = vertical_gradient((14, 10, 62), (120, 50, 140), (20, 80, 110))
    img = nebula(img, [(180, 360, 340, (255, 120, 190), 105),
                       (740, 420, 330, (60, 210, 255), 105),
                       (450, 1050, 400, (255, 180, 110), 75)])
    img = stars(img, 88, 560)
    img = glow_disc(img, 450, 520, 360, (255, 214, 150), alpha=150)
    img = planet(img, 450, 500, 255, (255, 246, 226), (255, 186, 150),
                 (150, 80, 170), band=(255, 226, 190))
    img = chrome_ring(img, 450, 500, 425, 112, tilt=12)
    img = sigil(img, 450, 500, 330, color=(255, 226, 170), teeth=36)
    img = ridge(img, 1240, 100, (22, 14, 58), 15)
    img = ridge(img, 1360, 80, (11, 8, 38), 16)
    img = traveller(img, 450, 1335, 640, face=True)
    img = chrome_title(img, W // 2, 1362, "ASTRAL AGE", 92, spacing=15)
    spaced_text(img, W // 2, 1486, "THE PILOT ARRIVES",
                font(SANS, 34), PALE_GOLD, spacing=7)
    return vignette(img)


SHOTS_FN = [shot1_opening, shot2_causeway, shot3_gate, shot4_serpent,
            shot5_temple, shot6_ribbon, shot7_eclipse, shot8_payoff]


# ------------------------------------------------------------------- motion
def animate(shots, frame_dir):
    """Slow zoom per shot, rising star-dust, 0.8 s crossfades between shots."""
    os.makedirs(frame_dir, exist_ok=True)
    per_shot = FPS * SHOT_SECONDS
    fade = int(FPS * 0.8)
    rng = random.Random(99)
    dust = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(14, 46),
             rng.uniform(1.5, 4.0)) for _ in range(90)]
    index = 0
    for s, base in enumerate(shots):
        zoom_in = s % 2 == 0
        for f in range(per_shot):
            t = f / (per_shot - 1)
            zoom = 1.0 + 0.085 * (t if zoom_in else 1 - t)
            cw, ch = int(W / zoom), int(H / zoom)
            x0 = (W - cw) // 2 + int(18 * math.sin(t * math.pi) * (1 if zoom_in else -1))
            y0 = (H - ch) // 2
            frame = base.crop((x0, y0, x0 + cw, y0 + ch)).resize(
                (720, 1280), Image.LANCZOS)
            d = ImageDraw.Draw(frame, "RGBA")
            now = (s * per_shot + f) / FPS
            for dx, dy, speed, r in dust:
                y = (dy - speed * now) % H
                x = (dx + 26 * math.sin(now * 0.7 + dy)) * 0.8
                a = int(90 + 90 * math.sin(now * 2.2 + dx))
                d.ellipse([x - r, y * 0.8 - r, x + r, y * 0.8 + r],
                          fill=(220, 245, 255, max(0, a)))
            if s > 0 and f < fade:  # crossfade in from the previous shot
                prev = shots[s - 1].resize((720, 1280), Image.LANCZOS)
                frame = Image.blend(prev, frame, (f + 1) / (fade + 1))
            frame.save(os.path.join(frame_dir, "f%04d.jpg" % index),
                       quality=92)
            index += 1
    return index


# -------------------------------------------------------------------- score
def synth_score(path):
    """Original New Age score: slow pads, bell arpeggio, soft sub pulse."""
    rate = 44100
    chords = [  # one chord per shot, A minor journey home
        [110.00, 164.81, 261.63, 329.63, 493.88],   # Am(add9)
        [87.31, 174.61, 261.63, 329.63, 440.00],    # Fmaj7
        [130.81, 196.00, 261.63, 329.63, 493.88],   # Cmaj7
        [98.00, 196.00, 246.94, 293.66, 440.00],    # G6
        [110.00, 220.00, 261.63, 329.63, 587.33],   # Am
        [73.42, 146.83, 220.00, 349.23, 523.25],    # Dm9
        [82.41, 164.81, 246.94, 329.63, 415.30],    # E
        [110.00, 164.81, 220.00, 329.63, 523.25],   # Am home
    ]
    total = int(rate * DURATION)
    samples = [0.0] * total
    for s, chord in enumerate(chords):
        start = int(s * SHOT_SECONDS * rate)
        length = int(SHOT_SECONDS * rate * 1.25)  # pads bleed into next shot
        for j, freq in enumerate(chord):
            gain = 0.16 / (1 + j * 0.55)
            for i in range(length):
                pos = start + i
                if pos >= total:
                    break
                t = i / rate
                env = min(1.0, t / 1.6) * min(1.0, (length / rate - t) / 1.8)
                trem = 0.85 + 0.15 * math.sin(2 * math.pi * 0.11 * t + j)
                v = (math.sin(2 * math.pi * freq * t)
                     + 0.35 * math.sin(2 * math.pi * freq * 2 * t + 0.4)
                     + 0.12 * math.sin(2 * math.pi * freq * 3 * t))
                samples[pos] += gain * env * trem * v
        # bell arpeggio: chord tones two octaves up, eighth-note sparkle
        rng = random.Random(40 + s)
        for step in range(12):
            freq = chord[rng.randrange(1, len(chord))] * 4
            at = start + int(step * 0.5 * rate)
            for i in range(int(rate * 1.4)):
                pos = at + i
                if pos >= total:
                    break
                t = i / rate
                env = math.exp(-3.2 * t)
                samples[pos] += 0.07 * env * (
                    math.sin(2 * math.pi * freq * t)
                    + 0.4 * math.sin(2 * math.pi * freq * 2.76 * t))
        # soft sub pulse on beats 1 and 3
        for beat in (0.0, 3.0):
            at = start + int(beat * rate)
            for i in range(int(rate * 1.1)):
                pos = at + i
                if pos >= total:
                    break
                t = i / rate
                samples[pos] += 0.16 * math.exp(-2.4 * t) * math.sin(
                    2 * math.pi * chord[0] / 2 * t)
    peak = max(1e-9, max(abs(v) for v in samples))
    scale = 0.82 / peak
    with wave.open(path, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        frames = bytearray()
        for i, v in enumerate(samples):
            fade = min(1.0, i / (rate * 0.8), (total - i) / (rate * 1.6))
            left = int(32767 * v * scale * fade)
            right = int(32767 * v * scale * fade * 0.96)
            frames += struct.pack("<hh", left, right)
        wav.writeframes(bytes(frames))


# --------------------------------------------------------------------- main
def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    build = os.path.join(HERE, "build")
    frame_dir = os.path.join(build, "frames")
    os.makedirs(build, exist_ok=True)
    shots = []
    for i, fn in enumerate(SHOTS_FN):
        img = fn()
        img.save(os.path.join(build, "shot-%d.png" % i))
        shots.append(img)
        print("painted shot", i + 1)
    count = animate(shots, frame_dir)
    print("frames:", count)
    score = os.path.join(build, "score.wav")
    synth_score(score)
    video = os.path.join(HERE, "video.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
         "-i", os.path.join(frame_dir, "f%04d.jpg"), "-i", score,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
         "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
         "-t", str(DURATION), "-movflags", "+faststart", video])
    make_sheet(video)
    print("done:", video)


def make_sheet(video):
    """The exact stills sheet the brief prescribes (8 stills, 4x2 tile)."""
    duration = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", video]).decode().strip())
    for i in range(8):
        at = (i + 0.5) * duration / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % at, "-i", video,
             "-frames:v", "1", "-vf",
             "scale=248:441:force_original_aspect_ratio=decrease,"
             "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             os.path.join(HERE, "still-%d.png" % i)])
    sheet = os.path.join(HERE, "keyframes.jpg")
    run(["ffmpeg", "-v", "error", "-y", "-i",
         os.path.join(HERE, "still-%d.png"), "-vf",
         "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
         sheet])
    for i in range(8):
        os.remove(os.path.join(HERE, "still-%d.png" % i))
    print("sheet:", sheet, os.path.getsize(sheet), "bytes")


if __name__ == "__main__":
    main()
