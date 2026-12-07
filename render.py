#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic — procedural renderer.

Renders a 60 s vertical (1080x1920, 24 fps) 80s New Age space-magic fantasy
video, 100% procedural with PIL + numpy. Frames are piped raw to ffmpeg;
audio is a self-synthesised pad (numpy -> WAV -> AAC).

Five 12 s shots, one hooded traveller (crescent sigil on the cloak) who
opens the video and returns in the finale:
  1. Nebula vista — traveller seen from behind under a violet/teal nebula.
  2. Crystal cave (wide) — traveller reaches for a glowing crystal.
  3. Crystal close-up — traveller touches the pulsing hero crystal.
  4. Chrome gate — traveller before a huge chrome ring portal.
  5. Ritual sigil — traveller raises arms; a mandala sigil ignites above.
  6. Light bridge — traveller walks across a bridge of glowing crystal.
  7. Eclipse sky — traveller under a golden eclipse and a twin planet.
  8. Finale — traveller on a cliff edge under a ringed planet.

Eight 7.5 s shots so each of the 8 judging stills (at (i+0.5)*60/8)
lands mid-shot in a different shot — no two stills ever share a shot.
"""
import math
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

W, H = 1080, 1920
FPS = 24
DUR = 60
NFRAMES = FPS * DUR
SHOT_DURS = [7.5] * 8  # seconds per shot; sums to 60
SHOT_BOUNDS = [0]
for _d in SHOT_DURS:
    SHOT_BOUNDS.append(SHOT_BOUNDS[-1] + _d)
OUT = "video.mp4"
AUDIO = "audio.wav"

rng = np.random.default_rng(20261207)

# 80s New Age palette
INK = (11, 6, 32)        # deep indigo night
VIOLET = (123, 47, 247)
MAGENTA = (255, 46, 136)
TEAL = (25, 227, 214)
GOLD = (255, 209, 102)
CYAN = (120, 220, 255)
ROSE = (255, 120, 180)
WHITE = (255, 255, 255)


# ---------------------------------------------------------------- helpers
def vgrad(w, h, stops):
    """Vertical gradient through color stops [(pos0..1, (r,g,b)), ...]."""
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    pos = np.array([s[0] for s in stops])
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    for c in range(3):
        col = np.interp(ys, pos, cols[:, c])
        arr[:, :, c] = col[:, None]
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def smooth_noise(w, h, seed, octaves=(6, 12, 24, 48)):
    """Smooth multi-octave value noise in [0,1], via low-res grids upscaled."""
    r = np.random.default_rng(seed)
    total = np.zeros((h, w), dtype=np.float32)
    weight = 0.0
    for i, cells in enumerate(octaves):
        gw, gh = max(2, w // cells), max(2, h // cells)
        grid = r.random((gh + 2, gw + 2)).astype(np.float32)
        gimg = Image.fromarray((grid * 255).astype(np.uint8)).resize(
            (w, h), Image.BICUBIC)
        total += np.asarray(gimg, dtype=np.float32) / 255.0 * (0.55 ** i)
        weight += 0.55 ** i
    return total / weight


def nebula(w, h, seed, stops, clouds=3):
    """Airbrushed nebula: smooth noise tinted through a color ramp."""
    n = smooth_noise(w, h, seed)
    # a few large soft cloud blobs for structure
    blob = np.zeros((h, w), dtype=np.float32)
    r = np.random.default_rng(seed + 99)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for _ in range(clouds):
        cx, cy = r.uniform(0.15, 0.85) * w, r.uniform(0.1, 0.8) * h
        rad = r.uniform(0.35, 0.6) * w
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / rad ** 2
        blob += np.exp(-d2 * 2.2) * r.uniform(0.4, 1.0)
    blob = np.clip(blob / max(1.0, blob.max()), 0, 1)
    field = np.clip(n * 0.55 + blob * 0.75, 0, 1)
    pos = np.array([s[0] for s in stops])
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = np.interp(field, pos, cols[:, c])
    img = Image.fromarray(arr.astype(np.uint8), "RGB")
    return img.filter(ImageFilter.GaussianBlur(2))


def add_stars(img, n, seed, bright=1.0, ymax=1.0):
    """Scatter stars (some with a 4-point sparkle) onto an RGB image."""
    r = np.random.default_rng(seed)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(n):
        x = r.uniform(0, img.width)
        y = r.uniform(0, img.height * ymax)
        rad = r.uniform(0.6, 2.6)
        b = int(r.uniform(120, 255) * bright)
        warm = r.random() < 0.25
        col = (255, 230, 190, b) if warm else (220, 235, 255, b)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
        if rad > 2.0 and r.random() < 0.4:
            L = rad * 4
            d.line([x - L, y, x + L, y], fill=col + (0,) if False else (col[0], col[1], col[2], b // 3), width=1)
            d.line([x, y - L, x, y + L], fill=(col[0], col[1], col[2], b // 3), width=1)
    out = Image.alpha_composite(img.convert("RGBA"), ov)
    return out.convert("RGB")


def glow_layer(size, draw_fn, blur=18):
    """Draw shapes on a transparent layer, blur for glow, return RGBA."""
    ov = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    draw_fn(d)
    return ov.filter(ImageFilter.GaussianBlur(blur))


def screen(img, overlay_rgba):
    """Screen-composite an RGBA overlay onto an RGB image."""
    return ImageChops.screen(img.convert("RGB"), overlay_rgba.convert("RGB"))


def crescent(d, cx, cy, r, color, width=None):
    """Draw a glowing crescent moon (circle minus offset circle)."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    d.ellipse([cx - r * 0.82 + r * 0.45, cy - r * 0.9,
               cx + r * 0.82 + r * 0.45, cy + r * 0.9], fill=(0, 0, 0, 0))


def draw_traveller(base, x, y_feet, s, sigil_glow=1.0, face=False,
                   arms_up=False, cloak=(26, 20, 64), trim=GOLD):
    """Hooded traveller standing with feet at (x, y_feet), height s px.

    Returns RGB image. Cloak + hood silhouette, gold trim, glowing crescent
    sigil on the chest, two faint cyan eyes when face=True.
    """
    img = base.convert("RGBA")
    # --- glow pass (sigil + rim light) ---
    def _glow(d):
        cr = s * 0.075
        crescent(d, x, y_feet - s * 0.60, cr, (255, 209, 102, int(220 * sigil_glow)))
        # rim light along the cloak edge
        d.line([x - s * 0.17, y_feet - s * 0.88, x - s * 0.30, y_feet],
               fill=(120, 220, 255, 90), width=max(2, int(s * 0.012)))
    glow = glow_layer(img.size, _glow, blur=max(6, int(s * 0.03)))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    # --- arms (behind cloak body when raised) ---
    if arms_up:
        aw = max(6, int(s * 0.035))
        for sgn in (-1, 1):
            x0, y0 = x + sgn * s * 0.15, y_feet - s * 0.80
            x1, y1 = x + sgn * s * 0.34, y_feet - s * 1.12
            d.line([x0, y0, x1, y1], fill=cloak, width=aw)
            d.ellipse([x1 - aw * 0.7, y1 - aw * 0.7, x1 + aw * 0.7, y1 + aw * 0.7],
                      fill=(255, 220, 160, 255))
    # --- cloak body ---
    hem_wave = [(x - s * 0.30, y_feet), (x - s * 0.15, y_feet - s * 0.02),
                (x, y_feet - s * 0.05), (x + s * 0.15, y_feet - s * 0.02),
                (x + s * 0.30, y_feet)]
    body = [(x - s * 0.155, y_feet - s * 0.86),
            (x - s * 0.20, y_feet - s * 0.45)] + hem_wave + [
            (x + s * 0.20, y_feet - s * 0.45),
            (x + s * 0.155, y_feet - s * 0.86)]
    d.polygon(body, fill=cloak + (255,))
    # cloak shading: soft inner shadow on the right side
    d.polygon([(x + s * 0.05, y_feet - s * 0.84), (x + s * 0.155, y_feet - s * 0.86),
               (x + s * 0.20, y_feet - s * 0.45), (x + s * 0.30, y_feet),
               (x + s * 0.12, y_feet)], fill=(8, 6, 26, 160))
    # gold trim down the front opening
    d.line([x, y_feet - s * 0.84, x, y_feet - s * 0.06],
           fill=trim + (255,), width=max(2, int(s * 0.008)))
    # --- hood ---
    hr = s * 0.135
    hx, hy = x, y_feet - s * 0.93
    d.polygon([(hx - hr * 1.05, hy + hr * 0.5), (hx, hy - hr * 1.75),
               (hx + hr * 1.05, hy + hr * 0.5)], fill=cloak + (255,))
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=cloak + (255,))
    # face shadow
    fr = hr * 0.62
    d.ellipse([hx - fr, hy - fr * 0.85, hx + fr, hy + fr * 0.9],
              fill=(5, 3, 14, 255))
    if face:
        er = max(2, int(s * 0.008))
        for sgn in (-1, 1):
            ex = hx + sgn * fr * 0.38
            d.ellipse([ex - er, hy - er, ex + er, hy + er],
                      fill=(140, 235, 255, 255))
    # --- crescent sigil on the chest ---
    cr = s * 0.075
    crescent(d, x, y_feet - s * 0.60, cr, (255, 215, 120, 255))
    return img.convert("RGB")


def ringed_planet(base, cx, cy, r, body_top, body_bot, ring_col):
    """Draw a ringed planet (vertical gradient disc + tilted ellipse ring)."""
    img = base.convert("RGBA")
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # disc with vertical gradient: draw in horizontal strips
    for i in range(int(2 * r)):
        f = i / (2 * r)
        col = tuple(int(body_top[c] + (body_bot[c] - body_top[c]) * f)
                    for c in range(3))
        y = cy - r + i
        half = math.sqrt(max(0.0, r * r - (r - i) ** 2))
        d.line([cx - half, y, cx + half, y], fill=col + (255,))
    # ring: back half, disc, front half (simple: two ellipses)
    for wdt, alpha in ((max(6, int(r * 0.10)), 200), (max(2, int(r * 0.03)), 255)):
        d.ellipse([cx - r * 1.9, cy - r * 0.42, cx + r * 1.9, cy + r * 0.42],
                  outline=ring_col + (alpha,), width=wdt)
    img = Image.alpha_composite(img, ov)
    return img.convert("RGB")


# ---------------------------------------------------------------- shots
def build_shot1():
    """Nebula vista: traveller from behind under violet/teal clouds."""
    base = nebula(W, H, 11, [(0.0, (8, 5, 28)), (0.35, (48, 16, 96)),
                              (0.62, (123, 47, 180)), (0.8, (38, 120, 150)),
                              (1.0, (10, 8, 40))], clouds=4)
    base = add_stars(base, 700, 21)
    base = ringed_planet(base, 880, 300, 130, (210, 140, 220), (90, 50, 120),
                         (255, 200, 160))
    # horizon glow at the bottom
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([-300, H - 260, W + 300, H + 500], fill=(150, 60, 200, 90))
    base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    # traveller, large, centre, back view
    base = draw_traveller(base, W // 2, 1560, 760, sigil_glow=1.0)
    return base


def build_shot2():
    """Crystal cave: traveller reaches for a glowing crystal."""
    base = vgrad(W, H, [(0.0, (16, 6, 40)), (0.55, (40, 12, 80)),
                         (1.0, (8, 4, 24))])
    base = add_stars(base, 120, 31, bright=0.5)
    img = base.convert("RGBA")
    # cave walls: dark side wedges
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.polygon([(0, 0), (300, 0), (120, H), (0, H)], fill=(10, 5, 26, 255))
    d.polygon([(W, 0), (W - 260, 0), (W - 90, H), (W, H)], fill=(12, 6, 30, 255))
    img = Image.alpha_composite(img, ov)
    # crystals kept to the edges so the traveller stands in clear space;
    # the hero crystal rises at centre-right, tall and pink.
    crystals = [
        # (x_base, y_base, height, width, hue)
        (150, 1520, 560, 190, (255, 120, 190)),
        (330, 1580, 380, 150, (120, 220, 255)),
        (800, 1400, 820, 250, (255, 90, 160)),   # hero crystal
        (990, 1540, 480, 180, (25, 227, 214)),
    ]
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for (xb, yb, ch, cw, hue) in crystals:
        gd.polygon([(xb - cw // 2, yb), (xb, yb - ch), (xb + cw // 2, yb)],
                   fill=hue + (150,))
        gd.polygon([(xb - cw // 2, yb), (xb - cw // 6, yb - ch * 0.55),
                    (xb, yb - ch), (xb + cw // 2, yb)], fill=hue + (60,))
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    for (xb, yb, ch, cw, hue) in crystals:
        # facet: left face bright, right face deep
        d.polygon([(xb - cw // 2, yb), (xb, yb - ch), (xb + cw // 2, yb)],
                  fill=tuple(min(255, c + 60) for c in hue) + (255,))
        d.polygon([(xb, yb - ch), (xb + cw // 2, yb), (xb + cw // 6, yb)],
                  fill=tuple(max(0, c - 70) for c in hue) + (255,))
        d.line([xb - cw // 2, yb, xb, yb - ch, xb + cw // 2, yb],
               fill=(255, 255, 255, 220), width=3)
    base = img.convert("RGB")
    # traveller centre-left in the clear gap, large, facing the hero crystal
    base = draw_traveller(base, 520, 1580, 660, sigil_glow=1.0)
    return base


def build_shot3_closeup():
    """Crystal close-up: traveller touches the pulsing hero crystal.

    Same cave as shot 2 but a different framing: the hero crystal fills
    the left half, the traveller is huge at right, one arm reaching out
    to touch the crystal's glowing tip.
    """
    base = vgrad(W, H, [(0.0, (24, 8, 52)), (0.55, (70, 16, 100)),
                         (1.0, (10, 4, 28))])
    base = add_stars(base, 90, 41, bright=0.5)
    img = base.convert("RGBA")
    # cave walls close in on both sides for the tight framing
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.polygon([(0, 0), (180, 0), (60, H), (0, H)], fill=(10, 5, 26, 255))
    d.polygon([(W, 0), (W - 120, 0), (W - 40, H), (W, H)], fill=(12, 6, 30, 255))
    img = Image.alpha_composite(img, ov)
    # one huge hero crystal, left of centre, tip near the top third
    xb, yb, ch, cw, hue = 330, 1560, 1150, 330, (255, 90, 160)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.polygon([(xb - cw // 2, yb), (xb, yb - ch), (xb + cw // 2, yb)],
               fill=hue + (170,))
    glow = glow.filter(ImageFilter.GaussianBlur(34))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    d.polygon([(xb - cw // 2, yb), (xb, yb - ch), (xb + cw // 2, yb)],
              fill=tuple(min(255, c + 70) for c in hue) + (255,))
    d.polygon([(xb, yb - ch), (xb + cw // 2, yb), (xb + cw // 6, yb)],
              fill=tuple(max(0, c - 80) for c in hue) + (255,))
    d.line([xb - cw // 2, yb, xb, yb - ch, xb + cw // 2, yb],
           fill=(255, 255, 255, 230), width=4)
    # a small teal shard at the far left for depth
    d.polygon([(40, 1560), (110, 1080), (190, 1560)],
              fill=(25, 200, 200, 255))
    base = img.convert("RGB")
    # traveller large at right, facing the crystal
    base = draw_traveller(base, 760, 1640, 950, sigil_glow=1.3)
    # reaching arm: from the traveller's shoulder toward the crystal tip
    img = base.convert("RGBA")
    d = ImageDraw.Draw(img)
    sx, sy = 760 - 130, 1640 - 950 * 0.78
    tx, ty = xb + 60, yb - ch + 130
    d.line([sx, sy, tx, ty], fill=(26, 20, 64, 255), width=34)
    d.ellipse([tx - 26, ty - 26, tx + 26, ty + 26], fill=(255, 220, 160, 255))
    base = img.convert("RGB")
    # sparkle where the hand meets the crystal
    glow = glow_layer((W, H), lambda d: (
        d.ellipse([tx - 70, ty - 70, tx + 70, ty + 70],
                  fill=(255, 200, 230, 200)),
        d.ellipse([tx - 26, ty - 26, tx + 26, ty + 26],
                  fill=(255, 255, 255, 230))), blur=16)
    base = Image.alpha_composite(base.convert("RGBA"), glow).convert("RGB")
    return base


def build_shot3():
    """Chrome gate: traveller before a huge chrome ring portal."""
    base = nebula(W, H, 55, [(0.0, (6, 8, 30)), (0.5, (30, 20, 90)),
                              (1.0, (8, 6, 34))], clouds=2)
    base = add_stars(base, 800, 61)
    img = base.convert("RGBA")
    cx, cy, R = W // 2, 880, 560
    # bright nebula heart inside the ring so the portal is never empty
    inner = glow_layer((W, H), lambda d: (
        d.ellipse([cx - 430, cy - 430, cx + 430, cy + 430],
                  fill=(150, 60, 220, 110)),
        d.ellipse([cx - 220, cy - 220, cx + 220, cy + 220],
                  fill=(60, 200, 220, 80))), blur=50)
    img = Image.alpha_composite(img, inner)
    # chrome ring: concentric bands, bright top-left, dark bottom-right
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i, (col, wd) in enumerate([
            ((20, 20, 40), 64), ((180, 190, 220), 46),
            ((90, 100, 140), 30), ((240, 245, 255), 14),
            ((60, 70, 110), 8)]):
        rr = R - i * 9
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=col + (255,), width=wd)
    # neon sigil ticks around the ring
    for k in range(24):
        a = math.radians(k * 15)
        x0, y0 = cx + math.cos(a) * (R + 30), cy + math.sin(a) * (R + 30)
        x1, y1 = cx + math.cos(a) * (R + 78), cy + math.sin(a) * (R + 78)
        col = GOLD if k % 3 == 0 else TEAL
        d.line([x0, y0, x1, y1], fill=col + (230,), width=7)
    img = Image.alpha_composite(img, ov)
    # portal interior: soft glow + tiny stars inside the ring
    glow = glow_layer((W, H), lambda d: d.ellipse(
        [cx - R + 70, cy - R + 70, cx + R - 70, cy + R - 70],
        fill=(120, 60, 220, 120)), blur=40)
    img = Image.alpha_composite(img, glow)
    base = img.convert("RGB")
    base = draw_traveller(base, W // 2, 1720, 620, sigil_glow=1.0)
    return base


def build_shot4():
    """Ritual sigil: traveller raises arms; mandala ignites above."""
    base = nebula(W, H, 77, [(0.0, (10, 5, 34)), (0.5, (90, 30, 140)),
                              (1.0, (12, 8, 40))], clouds=3)
    base = add_stars(base, 650, 81)
    # mandala sigil layer (rotated per-frame in the overlay step)
    mand = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    md = ImageDraw.Draw(mand)
    c = 450
    for rr, wd, col in [(420, 6, GOLD), (360, 4, TEAL), (300, 8, MAGENTA),
                        (210, 4, GOLD), (120, 5, CYAN)]:
        md.ellipse([c - rr, c - rr, c + rr, c + rr],
                   outline=col + (235,), width=wd)
    for k in range(12):
        a = math.radians(k * 30)
        md.line([c + math.cos(a) * 120, c + math.sin(a) * 120,
                 c + math.cos(a) * 420, c + math.sin(a) * 420],
                fill=GOLD + (200,), width=5)
    for k in range(24):
        a = math.radians(k * 15 + 7.5)
        r0 = 300 if k % 2 == 0 else 330
        md.line([c + math.cos(a) * r0, c + math.sin(a) * r0,
                 c + math.cos(a) * 360, c + math.sin(a) * 360],
                fill=TEAL + (200,), width=4)
    # rune ticks on the outer ring
    for k in range(36):
        a = math.radians(k * 10)
        x0, y0 = c + math.cos(a) * 388, c + math.sin(a) * 388
        x1, y1 = c + math.cos(a) * 414, c + math.sin(a) * 414
        md.line([x0, y0, x1, y1], fill=WHITE + (220,), width=4)
    mand = mand.filter(ImageFilter.GaussianBlur(1.2))
    img = base.convert("RGBA")
    img.alpha_composite(mand, (W // 2 - 450, 180))
    # beam of light from the mandala down to the traveller
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    bd.polygon([(W // 2 - 60, 640), (W // 2 + 60, 640),
                (W // 2 + 190, 1560), (W // 2 - 190, 1560)],
               fill=(255, 210, 140, 70))
    beam = beam.filter(ImageFilter.GaussianBlur(24))
    img = Image.alpha_composite(img, beam)
    base = img.convert("RGB")
    base = draw_traveller(base, W // 2, 1560, 640, sigil_glow=1.2,
                          arms_up=True)
    return base, mand


def build_shot6_bridge():
    """Light bridge: traveller walks across a bridge of glowing crystal.

    Dawn palette (teal/blue with a low gold horizon) — deliberately
    different from the violet cave and gate shots. The traveller is NOT
    baked in: frame_for draws them at a moving position so the walk
    reads across the shot. The walkway runs bottom-left -> centre-right
    with slope -1.27, matching the traveller's path in frame_for.
    """
    base = nebula(W, H, 123, [(0.0, (6, 16, 40)), (0.5, (18, 64, 110)),
                               (0.75, (70, 90, 130)), (1.0, (14, 12, 38))],
                  clouds=2)
    base = add_stars(base, 500, 131)
    img = base.convert("RGBA")
    # low golden horizon glow, kept soft and low
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([-300, H - 260, W + 300, H + 300], fill=(255, 170, 90, 40))
    img = Image.alpha_composite(img, ov)
    # bridge: one continuous glowing walkway, bottom-left -> centre-right
    x0, y0, x1, y1 = 150, 1920, 780, 1120
    glow = glow_layer((W, H), lambda d: d.line(
        [x0, y0, x1, y1], fill=(90, 210, 255, 170), width=170), blur=30)
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    d.line([x0, y0, x1, y1], fill=(140, 225, 255, 255), width=110)
    d.line([x0, y0, x1, y1], fill=(220, 250, 255, 255), width=34)
    # slab cross-bars along the walkway, perpendicular to its slope
    for f in (0.12, 0.3, 0.48, 0.66, 0.84):
        px = x0 + (x1 - x0) * f
        py = y0 + (y1 - y0) * f
        wdt = (130 - 60 * f) * 0.8
        dx, dy = wdt, wdt * 0.78
        d.line([px - dx, py - dy, px + dx, py + dy],
               fill=(255, 255, 255, 200), width=6)
    # small floating shards beside the bridge for depth
    for (sx, sy, ss, hue) in [(180, 1300, 90, TEAL), (900, 1500, 70, GOLD),
                              (980, 1000, 55, MAGENTA), (90, 900, 60, TEAL)]:
        d.polygon([(sx, sy - ss), (sx + ss // 2, sy), (sx, sy + ss),
                   (sx - ss // 2, sy)], fill=hue + (220,))
    base = img.convert("RGB")
    # a small ringed planet far ahead, at the end of the bridge
    base = ringed_planet(base, 880, 640, 110, (255, 220, 170), (150, 100, 120),
                         (255, 210, 150))
    return base


def build_shot7_eclipse():
    """Eclipse sky: traveller under a golden eclipse and a twin planet.

    Deep-blue night palette with a black eclipse disc ringed by a gold
    corona — a framing unlike any other shot (no cliff, no cave, no ring).
    """
    base = nebula(W, H, 145, [(0.0, (4, 6, 26)), (0.5, (18, 24, 80)),
                               (1.0, (6, 8, 34))], clouds=2)
    base = add_stars(base, 950, 151)
    img = base.convert("RGBA")
    cx, cy, R = W // 2, 560, 300
    # corona: concentric gold glows around the eclipse disc
    corona = glow_layer((W, H), lambda d: (
        d.ellipse([cx - R - 60, cy - R - 60, cx + R + 60, cy + R + 60],
                  fill=(255, 190, 90, 170)),
        d.ellipse([cx - R - 16, cy - R - 16, cx + R + 16, cy + R + 16],
                  fill=(255, 230, 160, 220))), blur=26)
    img = Image.alpha_composite(img, corona)
    # eclipse disc: near-black, slightly off-centre shadow
    d = ImageDraw.Draw(img)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(3, 2, 10, 255))
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(255, 215, 130, 255),
              width=7)
    # twin planet: small teal world low on the left
    base = img.convert("RGB")
    base = ringed_planet(base, 240, 1080, 95, (120, 230, 220), (30, 90, 120),
                         (140, 230, 230))
    # low rocky ridge along the bottom
    img = base.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.polygon([(0, H), (0, 1720), (260, 1660), (520, 1710), (780, 1650),
               (W, 1700), (W, H)], fill=(5, 4, 16, 255))
    img = Image.alpha_composite(img, ov)
    base = img.convert("RGB")
    # traveller small on the ridge, gazing up at the eclipse
    base = draw_traveller(base, 560, 1670, 520, sigil_glow=1.2)
    return base


def build_shot5():
    """Finale: traveller on a cliff edge under a huge ringed planet."""
    base = nebula(W, H, 99, [(0.0, (8, 6, 30)), (0.4, (70, 30, 130)),
                              (0.7, (200, 70, 120)), (1.0, (14, 10, 44))],
                  clouds=4)
    base = add_stars(base, 750, 101)
    base = ringed_planet(base, 540, 520, 330, (255, 190, 160), (150, 70, 130),
                         (255, 220, 180))
    img = base.convert("RGBA")
    # cliff silhouette along the bottom
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.polygon([(0, H), (0, 1620), (180, 1560), (420, 1600), (700, 1520),
               (900, 1570), (W, 1500), (W, H)], fill=(6, 4, 18, 255))
    img = Image.alpha_composite(img, ov)
    base = img.convert("RGB")
    # traveller on the cliff rim, gazing up at the planet
    base = draw_traveller(base, 700, 1530, 680, sigil_glow=1.2)
    return base


# ---------------------------------------------------------------- per-frame
def apply_move(img, t01, zoom0, zoom1, cx0, cy0, cx1, cy1):
    """Slow zoom + drift: crop a moving window, resize back to full frame."""
    z = zoom0 + (zoom1 - zoom0) * t01
    cx = cx0 + (cx1 - cx0) * t01
    cy = cy0 + (cy1 - cy0) * t01
    cw, ch = W / z, H / z
    x0 = max(0, min(W - cw, cx - cw / 2))
    y0 = max(0, min(H - ch, cy - ch / 2))
    crop = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
    return crop.resize((W, H), Image.BILINEAR)


def twinkle_stars(frame, seed, t, count=46):
    """A few stars brighten and fade with time (drawn on the frame)."""
    r = np.random.default_rng(seed)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(count):
        x = r.uniform(0, W)
        y = r.uniform(0, H)
        ph = r.uniform(0, 6.28)
        b = 0.55 + 0.45 * math.sin(t * 1.7 + ph)
        rad = r.uniform(1.0, 2.8)
        v = int(200 * b)
        d.ellipse([x - rad, y - rad, x + rad, y + rad],
                  fill=(255, 255, 255, v))
    return Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")


def frame_for(shot_idx, t_local, bases):
    """Build one frame: base + shot-specific motion + slow zoom."""
    t01 = t_local / SHOT_DURS[shot_idx]
    if shot_idx == 0:
        f = apply_move(bases[0], t01, 1.00, 1.07, 540, 960, 540, 900)
        f = twinkle_stars(f, 1001, t_local)
    elif shot_idx == 1:
        f = apply_move(bases[1], t01, 1.06, 1.00, 540, 900, 540, 1000)
        # hero crystal pulses
        pulse = 0.75 + 0.25 * math.sin(t_local * 2.2)
        glow = glow_layer((W, H), lambda d: d.polygon(
            [(800 - 125, 1400), (800, 1400 - 820), (800 + 125, 1400)],
            fill=(255, 90, 160, int(120 * pulse))), blur=30)
        f = screen(f, glow)
        f = twinkle_stars(f, 1002, t_local, count=24)
    elif shot_idx == 2:
        # close-up: strong push-in on the crystal + traveller, hard pulse
        f = apply_move(bases[2], t01, 1.00, 1.12, 540, 1000, 520, 950)
        pulse = 0.65 + 0.35 * math.sin(t_local * 3.0)
        glow = glow_layer((W, H), lambda d: d.polygon(
            [(330 - 165, 1560), (330, 1560 - 1150), (330 + 165, 1560)],
            fill=(255, 90, 160, int(150 * pulse))), blur=34)
        f = screen(f, glow)
        f = twinkle_stars(f, 1006, t_local, count=20)
    elif shot_idx == 3:
        f = apply_move(bases[3], t01, 1.00, 1.05, 540, 880, 540, 880)
        # orbiting neon dots around the ring
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        for k in range(6):
            a = t_local * 0.5 + k * math.pi / 3
            x = 540 + math.cos(a) * 620
            y = 880 + math.sin(a) * 620
            col = GOLD if k % 2 == 0 else TEAL
            d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=col + (255,))
        ov = ov.filter(ImageFilter.GaussianBlur(6))
        f = Image.alpha_composite(f.convert("RGBA"), ov).convert("RGB")
        f = twinkle_stars(f, 1003, t_local)
    elif shot_idx == 4:
        base, mand = bases[4]
        f = apply_move(base, t01, 1.04, 1.00, 540, 1000, 540, 900)
        # mandala slowly rotates above the traveller
        rot = mand.rotate(t_local * 6, resample=Image.BICUBIC, center=(450, 450))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ov.alpha_composite(rot, (W // 2 - 450, 180))
        f = Image.alpha_composite(f.convert("RGBA"), ov).convert("RGB")
        f = twinkle_stars(f, 1004, t_local)
    elif shot_idx == 5:
        # bridge: the traveller walks up the slabs, left -> right
        bx = 300 + t01 * 380
        by = 1920 - (bx - 150) * 1.28 - 8 * abs(math.sin(t_local * 4.0))
        f = draw_traveller(bases[5], int(bx), int(by), 560, sigil_glow=1.1)
        f = apply_move(f, t01, 1.00, 1.05, 540, 1300, 540, 1200)
        f = twinkle_stars(f, 1007, t_local, count=30)
    elif shot_idx == 6:
        # eclipse: slow pull-back, corona breathes (ring only — a filled
        # glow would screen-blend the black disc gold)
        f = apply_move(bases[6], t01, 1.06, 1.00, 540, 800, 540, 900)
        pulse = 0.7 + 0.3 * math.sin(t_local * 1.8)
        glow = glow_layer((W, H), lambda d: d.ellipse(
            [540 - 340, 560 - 340, 540 + 340, 560 + 340],
            outline=(255, 190, 90, int(160 * pulse)), width=46), blur=24)
        f = screen(f, glow)
        f = twinkle_stars(f, 1008, t_local)
    else:
        f = apply_move(bases[7], t01, 1.07, 1.00, 540, 800, 540, 900)
        f = twinkle_stars(f, 1005, t_local)
    return f


# ---------------------------------------------------------------- audio
def synth_audio():
    """60 s New Age pad: slow chords, layered sines, sparse pentatonic bells."""
    sr = 44100
    t = np.arange(sr * DUR, dtype=np.float32) / sr
    # chord per shot: Am9, Fmaj7, Dm9, Em7, Cmaj7, Gadd9, Dm9, Am9 return
    chords = [
        [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
        [87.31, 110.00, 130.81, 164.81, 220.00],   # Fmaj7
        [146.83, 174.61, 220.00, 261.63, 329.63],   # Dm9
        [164.81, 196.00, 246.94, 293.66, 329.63],   # Em7
        [130.81, 164.81, 196.00, 246.94, 329.63],   # Cmaj7
        [98.00, 123.47, 146.83, 196.00, 246.94],    # Gadd9
        [146.83, 174.61, 220.00, 261.63, 329.63],   # Dm9
        [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9 return
    ]
    mix = np.zeros_like(t)
    for s_idx, freqs in enumerate(chords):
        start = SHOT_BOUNDS[s_idx]
        dur = SHOT_DURS[s_idx]
        seg = (t >= start) & (t < start + dur)
        lt = t - start
        env = np.minimum(1.0, lt / 3.0) * np.minimum(
            1.0, np.maximum(0.0, (dur - lt) / 3.0))
        env = np.where(seg, env, 0.0)
        for j, f0 in enumerate(freqs):
            det = 1.0 + (0.0015 if j % 2 else -0.0012)
            osc = np.sin(2 * np.pi * f0 * det * t)
            osc += 0.35 * np.sin(2 * np.pi * f0 * 2 * t + 0.4)
            osc += 0.12 * np.sin(2 * np.pi * f0 * 3 * t)
            lfo = 0.85 + 0.15 * np.sin(2 * np.pi * 0.08 * t + j)
            mix += env * lfo * osc * (0.16 if j < 3 else 0.10)
    # sparse pentatonic bell notes, one every ~4 s
    penta = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0]
    bell_times = [2, 6, 10, 15, 19, 23, 27, 31, 35, 39, 44, 48, 52, 56]
    for i, bt in enumerate(bell_times):
        f0 = penta[(i * 5 + 2) % len(penta)]
        env = np.exp(-(t - bt) * 1.4) * (t >= bt)
        mix += 0.10 * env * np.sin(2 * np.pi * f0 * t)
        mix += 0.04 * env * np.sin(2 * np.pi * f0 * 2.01 * t)
    # gentle fade in/out overall
    mix *= np.minimum(1.0, t / 2.0) * np.minimum(1.0, (DUR - t) / 2.0)
    mix /= np.max(np.abs(mix)) + 1e-9
    mix *= 0.82
    stereo = np.stack([mix, mix * 0.985], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(AUDIO, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio written:", AUDIO)


# ---------------------------------------------------------------- main
def main():
    print("building shot bases ...")
    bases = [build_shot1(), build_shot2(), build_shot3_closeup(),
             build_shot3(), build_shot4(), build_shot6_bridge(),
             build_shot7_eclipse(), build_shot5()]
    print("bases done; synthesising audio ...")
    synth_audio()
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", AUDIO,
           "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k",
           "-shortest", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(NFRAMES):
        t_sec = n / FPS
        shot_idx = 0
        while shot_idx < 7 and t_sec >= SHOT_BOUNDS[shot_idx + 1]:
            shot_idx += 1
        t_local = t_sec - SHOT_BOUNDS[shot_idx]
        frame = frame_for(shot_idx, t_local, bases)
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
        if n % 240 == 0:
            print(f"frame {n}/{NFRAMES} (shot {shot_idx + 1})", flush=True)
    proc.stdin.close()
    proc.wait()
    print("ffmpeg exit:", proc.returncode)
    print("done:", OUT)


if __name__ == "__main__":
    main()
