#!/usr/bin/env python3
"""Render the news-image-20261207 front page (1024x1024 PNG).

Reads brief.json (same directory) + ne_110m_land.geojson (assets/) and draws
the whole page with PIL: flat editorial illustrations, one drawn ornament per
lead and grid tile, and map pins from real latitude/longitude on an
equirectangular projection of Natural Earth 110m land data.

Deterministic: no randomness anywhere; the same brief always renders the
same bytes. Usage: python3 render.py [output_path]  (default build/entry.png)
"""
import json
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W = H = 1024
MARGIN = 14

# ---------------------------------------------------------------- fonts
FD = "/usr/share/fonts/truetype/dejavu"
FL = "/usr/share/fonts/truetype/liberation"


def font(path, size):
    return ImageFont.truetype(path, size)


SERIF_B = os.path.join(FD, "DejaVuSerif-Bold.ttf")
SANS = os.path.join(FD, "DejaVuSans.ttf")
SANS_B = os.path.join(FD, "DejaVuSans-Bold.ttf")
SERIF = os.path.join(FD, "DejaVuSerif.ttf")

# ---------------------------------------------------------------- palette
INK = (24, 24, 22)
PAPER = (250, 247, 238)
PAPER2 = (244, 239, 226)
RULE = (24, 24, 22)
MUTED = (96, 92, 84)
OCEAN = (205, 226, 232)
LAND = (232, 222, 196)
LAND_EDGE = (150, 138, 110)
BADGE = {"CONFIRMED": (27, 94, 60), "OFFICIAL": (30, 80, 160), "REPORTED": (176, 120, 20)}

REGION_COLOURS = {
    "Europe": (52, 110, 200),
    "Middle East": (46, 148, 84),
    "Africa": (228, 128, 36),
    "Asia": (198, 52, 52),
    "North America": (128, 84, 196),
    "Latin America": (178, 124, 224),
    "Oceania": (110, 110, 110),
}

# Flat illustration background tints, keyed by motif.
MOTIF_BG = {
    "flags": (214, 228, 240), "rocket": (220, 228, 240), "chart": (220, 236, 224),
    "arch": (236, 224, 208), "dome": (232, 226, 214), "chess": (226, 226, 226),
    "waves": (200, 224, 232), "city": (224, 224, 232), "mountain": (214, 230, 220),
    "flame": (248, 224, 196), "scales": (232, 228, 216), "globe": (204, 226, 232),
    "ball": (220, 240, 214), "leaf": (216, 236, 208), "gear": (228, 228, 228),
    "book": (236, 228, 204), "mic": (236, 220, 228), "hand": (240, 226, 214),
    "coin": (244, 232, 196), "crown": (244, 236, 200),
}

# ---------------------------------------------------------------- text helpers

def wrap(draw, text, fnt, max_w):
    """Greedy word wrap; returns a list of lines that fit max_w."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_lines(draw, text, fnt, max_w, max_lines, min_size=9):
    """Wrap text, shrinking the font until it fits max_lines. Returns
    (lines, font). Never silently drops words; shrinks instead."""
    size = fnt.size
    cur_font = fnt
    while size >= min_size:
        lines = wrap(draw, text, cur_font, max_w)
        if len(lines) <= max_lines:
            return lines, cur_font
        size -= 1
        cur_font = ImageFont.truetype(cur_font.path, size)
    return wrap(draw, text, cur_font, max_w), cur_font


def text_h(draw, lines, fnt, leading=1.2):
    return int(len(lines) * fnt.size * leading)


def draw_lines(draw, x, y, lines, fnt, fill=INK, leading=1.2, align="left",
               max_w=None):
    for line in lines:
        if align == "center" and max_w is not None:
            lx = x + (max_w - draw.textlength(line, font=fnt)) // 2
        else:
            lx = x
        draw.text((lx, y), line, font=fnt, fill=fill)
        y += int(fnt.size * leading)
    return y


def badge(draw, x, y, status):
    """Status badge; returns width used."""
    fnt = font(SANS_B, 10)
    label = status
    w = int(draw.textlength(label, font=fnt)) + 10
    h = 15
    draw.rounded_rectangle([x, y, x + w, y + h], radius=3, fill=BADGE[status])
    draw.text((x + 5, y + 2), label, font=fnt, fill=(255, 255, 255))
    return w


# ---------------------------------------------------------------- motifs
# Each painter draws a small flat editorial illustration inside box (x,y,w,h).
# All coordinates are relative to the box; nothing random.

def motif_flags(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["flags"])
    pole = x + w * 0.18
    d.line([pole, y + 6, pole, y + h - 6], fill=(90, 90, 90), width=3)
    d.polygon([(pole, y + 8), (pole + w * 0.42, y + 16), (pole, y + 26)],
              fill=(52, 110, 200))
    pole2 = x + w * 0.62
    d.line([pole2, y + 6, pole2, y + h - 6], fill=(90, 90, 90), width=3)
    d.polygon([(pole2, y + 8), (pole2 + w * 0.30, y + 16), (pole2, y + 26)],
              fill=(198, 52, 52))
    d.rectangle([x, y + h - 10, x + w, y + h], fill=(120, 140, 110))


def motif_rocket(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["rocket"])
    cx, cy = x + w * 0.5, y + h * 0.46
    d.polygon([(cx, cy - 22), (cx + 11, cy + 4), (cx + 7, cy + 16),
               (cx - 7, cy + 16), (cx - 11, cy + 4)], fill=(230, 235, 240))
    d.ellipse([cx - 11, cy - 2, cx + 11, cy + 20], fill=(198, 52, 52))
    d.polygon([(cx - 11, cy + 10), (cx - 20, cy + 24), (cx - 8, cy + 18)],
              fill=(198, 52, 52))
    d.polygon([(cx + 11, cy + 10), (cx + 20, cy + 24), (cx + 8, cy + 18)],
              fill=(198, 52, 52))
    d.polygon([(cx - 5, cy + 18), (cx + 5, cy + 18), (cx, cy + 32)],
              fill=(240, 160, 40))
    for i, sx in enumerate((0.16, 0.84)):
        d.ellipse([x + w * sx - 2, y + 8 + i * 4, x + w * sx + 2, y + 12 + i * 4],
                  fill=(255, 255, 255))


def motif_chart(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["chart"])
    base = y + h - 12
    vals = [0.35, 0.55, 0.42, 0.72, 0.6, 0.88]
    bw = w / (len(vals) * 1.6)
    for i, v in enumerate(vals):
        bx = x + 8 + i * (bw * 1.6)
        bh = (h - 22) * v
        d.rectangle([bx, base - bh, bx + bw, base], fill=(46, 148, 84))
    d.line([x + 4, base, x + w - 4, base], fill=(60, 60, 60), width=2)
    d.line([x + 6, y + h - 14, x + w - 8, y + 10], fill=(198, 52, 52), width=2)


def motif_arch(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["arch"])
    cx = x + w * 0.5
    d.rectangle([cx - 16, y + 12, cx + 16, y + h - 8], fill=(90, 110, 150))
    d.pieslice([cx - 16, y - 4, cx + 16, y + 28], 180, 360, fill=(90, 110, 150))
    # columns: clamp so they stay valid even at the 22px grid height
    col_y0 = min(y + 18, y + h - 13)
    col_y1 = y + h - 12
    if col_y1 > col_y0:
        for i, col in enumerate(((240, 200, 60), (52, 110, 200), (198, 52, 52))):
            d.rectangle([cx - 12 + i * 9, col_y0, cx - 5 + i * 9, col_y1],
                        fill=col)
    d.rectangle([x, y + h - 8, x + w, y + h], fill=(120, 110, 90))


def motif_dome(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["dome"])
    cx = x + w * 0.5
    d.rectangle([cx - 22, y + h - 22, cx + 22, y + h - 6], fill=(150, 130, 100))
    d.pieslice([cx - 22, y + 4, cx + 22, y + h - 14], 180, 360,
               fill=(176, 150, 110))
    d.rectangle([cx - 2, y + 2, cx + 2, y + 12], fill=(120, 100, 70))
    d.ellipse([cx - 3, y, cx + 3, y + 6], fill=(240, 200, 60))


def motif_chess(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["chess"])
    s = min(w, h) - 16
    ox, oy = x + (w - s) // 2, y + (h - s) // 2
    cell = s / 4
    for r in range(4):
        for c in range(4):
            if (r + c) % 2 == 0:
                d.rectangle([ox + c * cell, oy + r * cell,
                             ox + (c + 1) * cell, oy + (r + 1) * cell],
                            fill=(40, 40, 40))
    d.ellipse([ox + cell * 1.2, oy + cell * 0.6, ox + cell * 1.8, oy + cell * 1.2],
              fill=(255, 255, 255), outline=(40, 40, 40))
    d.ellipse([ox + cell * 2.2, oy + cell * 2.6, ox + cell * 2.8, oy + cell * 3.2],
              fill=(40, 40, 40), outline=(255, 255, 255))


def motif_waves(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["waves"])
    for k, frac in enumerate((0.35, 0.55, 0.75)):
        yy0 = y + h * frac
        pts = []
        for i in range(17):
            px = x + w * i / 16
            py = yy0 + 5 * math.sin(i * math.pi / 4 + k)
            pts.append((px, py))
        d.line(pts, fill=(30, 90, 150), width=3, joint="curve")
    d.polygon([(x + w * 0.62, y + 6), (x + w * 0.78, y + 6),
               (x + w * 0.70, y + h * 0.32)], fill=(198, 52, 52))


def motif_city(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["city"])
    base = y + h - 8
    for i, (bw, bh) in enumerate(((0.16, 0.55), (0.13, 0.75), (0.18, 0.45),
                                  (0.12, 0.65), (0.16, 0.5))):
        bx = x + w * (0.06 + i * 0.18)
        d.rectangle([bx, base - h * bh, bx + w * bw, base], fill=(70, 80, 110))
        for wy in range(2):
            d.rectangle([bx + 3, base - h * bh + 6 + wy * 10, bx + 7,
                         base - h * bh + 10 + wy * 10], fill=(240, 200, 60))
    d.rectangle([x, base, x + w, y + h], fill=(110, 110, 120))


def motif_mountain(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["mountain"])
    d.polygon([(x + 4, y + h - 8), (x + w * 0.34, y + 8), (x + w * 0.62, y + h - 8)],
              fill=(90, 120, 90))
    d.polygon([(x + w * 0.30, y + h - 8), (x + w * 0.62, y + 14),
               (x + w * 0.94, y + h - 8)], fill=(60, 90, 70))
    d.polygon([(x + w * 0.34, y + 8), (x + w * 0.28, y + 20), (x + w * 0.40, y + 20)],
              fill=(255, 255, 255))
    d.ellipse([x + w * 0.72, y + 6, x + w * 0.86, y + 20], fill=(240, 200, 60))


def motif_flame(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["flame"])
    cx, cy = x + w * 0.5, y + h * 0.55
    d.polygon([(cx, cy - 20), (cx + 12, cy + 2), (cx + 6, cy + 16),
               (cx - 6, cy + 16), (cx - 12, cy + 2)], fill=(240, 120, 30))
    d.polygon([(cx, cy - 6), (cx + 6, cy + 8), (cx - 6, cy + 8)],
              fill=(240, 200, 60))


def motif_scales(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["scales"])
    cx = x + w * 0.5
    d.line([cx, y + 8, cx, y + h - 12], fill=(90, 80, 60), width=3)
    d.line([cx - 18, y + 14, cx + 18, y + 14], fill=(90, 80, 60), width=3)
    for sgn in (-1, 1):
        px = cx + sgn * 18
        d.line([px, y + 14, px, y + 26], fill=(90, 80, 60), width=2)
        d.pieslice([px - 9, y + 24, px + 9, y + 40], 0, 180, fill=(198, 52, 52))
    d.rectangle([cx - 12, y + h - 12, cx + 12, y + h - 8], fill=(90, 80, 60))


def motif_globe(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["globe"])
    cx, cy = x + w * 0.5, y + h * 0.5
    r = min(w, h) * 0.32
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(52, 110, 200))
    d.ellipse([cx - r * 0.45, cy - r * 0.7, cx + r * 0.2, cy - r * 0.1],
              fill=(46, 148, 84))
    d.ellipse([cx - r * 0.1, cy + r * 0.25, cx + r * 0.6, cy + r * 0.75],
              fill=(46, 148, 84))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(30, 80, 140), width=2)


def motif_ball(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["ball"])
    cx, cy = x + w * 0.5, y + h * 0.5
    r = min(w, h) * 0.3
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255),
              outline=(40, 40, 40), width=2)
    for ang in (30, 150, 270):
        a = math.radians(ang)
        d.line([cx, cy, cx + r * math.cos(a), cy + r * math.sin(a)],
               fill=(40, 40, 40), width=2)


def motif_leaf(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["leaf"])
    cx, cy = x + w * 0.5, y + h * 0.5
    d.pieslice([cx - 18, cy - 20, cx + 18, cy + 20], 200, 340, fill=(46, 148, 84))
    d.pieslice([cx - 18, cy - 20, cx + 18, cy + 20], 20, 160, fill=(70, 170, 100))
    d.line([cx - 14, cy + 14, cx + 14, cy - 14], fill=(30, 100, 50), width=2)


def motif_gear(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["gear"])
    cx, cy = x + w * 0.5, y + h * 0.5
    r = min(w, h) * 0.28
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        x1, y1 = cx + r * 0.8 * math.cos(a), cy + r * 0.8 * math.sin(a)
        x2, y2 = cx + r * 1.35 * math.cos(a), cy + r * 1.35 * math.sin(a)
        d.line([x1, y1, x2, y2], fill=(110, 110, 110), width=6)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(150, 150, 150))
    d.ellipse([cx - r * 0.4, cy - r * 0.4, cx + r * 0.4, cy + r * 0.4],
              fill=MOTIF_BG["gear"])


def motif_book(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["book"])
    cx, cy = x + w * 0.5, y + h * 0.5
    d.polygon([(cx - 20, cy - 14), (cx, cy - 8), (cx, cy + 14), (cx - 20, cy + 8)],
              fill=(240, 240, 235), outline=(90, 90, 90))
    d.polygon([(cx + 20, cy - 14), (cx, cy - 8), (cx, cy + 14), (cx + 20, cy + 8)],
              fill=(225, 225, 215), outline=(90, 90, 90))
    for i in range(3):
        d.line([cx - 16, cy - 8 + i * 7, cx - 4, cy - 5 + i * 7],
               fill=(120, 120, 120), width=1)
        d.line([cx + 4, cy - 5 + i * 7, cx + 16, cy - 8 + i * 7],
               fill=(120, 120, 120), width=1)


def motif_mic(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["mic"])
    cx, cy = x + w * 0.5, y + h * 0.42
    d.rounded_rectangle([cx - 9, cy - 16, cx + 9, cy + 8], radius=8,
                        fill=(90, 90, 110))
    d.arc([cx - 14, cy + 2, cx + 14, cy + 22], 0, 180, fill=(90, 90, 110), width=3)
    d.line([cx, cy + 22, cx, cy + 30], fill=(90, 90, 110), width=3)
    d.line([cx - 8, cy + 30, cx + 8, cy + 30], fill=(90, 90, 110), width=3)


def motif_hand(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["hand"])
    cx, cy = x + w * 0.5, y + h * 0.55
    d.ellipse([cx - 20, cy - 12, cx - 2, cy + 12], fill=(240, 200, 160))
    d.ellipse([cx + 2, cy - 12, cx + 20, cy + 12], fill=(220, 180, 140))
    d.rectangle([cx - 20, cy - 2, cx + 20, cy + 14], fill=(230, 190, 150))


def motif_coin(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["coin"])
    cx, cy = x + w * 0.5, y + h * 0.5
    r = min(w, h) * 0.3
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(240, 200, 60),
              outline=(180, 140, 30), width=2)
    d.text((cx - 4, cy - 8), "$", font=font(SANS_B, 16), fill=(140, 100, 20))


def motif_crown(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=MOTIF_BG["crown"])
    cx, cy = x + w * 0.5, y + h * 0.5
    d.polygon([(cx - 18, cy + 10), (cx - 18, cy - 8), (cx - 9, cy + 2),
               (cx, cy - 12), (cx + 9, cy + 2), (cx + 18, cy - 8),
               (cx + 18, cy + 10)], fill=(240, 200, 60),
              outline=(180, 140, 30))
    d.rectangle([cx - 18, cy + 10, cx + 18, cy + 14], fill=(198, 52, 52))


MOTIFS = {
    "flags": motif_flags, "rocket": motif_rocket, "chart": motif_chart,
    "arch": motif_arch, "dome": motif_dome, "chess": motif_chess,
    "waves": motif_waves, "city": motif_city, "mountain": motif_mountain,
    "flame": motif_flame, "scales": motif_scales, "globe": motif_globe,
    "ball": motif_ball, "leaf": motif_leaf, "gear": motif_gear,
    "book": motif_book, "mic": motif_mic, "hand": motif_hand,
    "coin": motif_coin, "crown": motif_crown,
}


def draw_motif(d, name, x, y, w, h):
    fn = MOTIFS.get(name, motif_globe)
    fn(d, x, y, w, h)
    d.rectangle([x, y, x + w, y + h], outline=(120, 115, 100), width=1)

# ---------------------------------------------------------------- map

LAT_TOP, LAT_BOT = 84.0, -58.0


def lon_to_x(lon, mx, mw):
    return mx + (lon + 180.0) / 360.0 * mw


def lat_to_y(lat, my, mh):
    return my + (LAT_TOP - lat) / (LAT_TOP - LAT_BOT) * mh


def draw_map(d, brief, mx, my, mw, mh):
    """Equirectangular world map from Natural Earth 110m land polygons.
    Returns list of pin pixel records for verification."""
    layer = Image.new("RGB", (mw, mh), OCEAN)
    ld = ImageDraw.Draw(layer)
    with open(os.path.join(HERE, "assets", "ne_110m_land.geojson")) as fh:
        geo = json.load(fh)
    for feat in geo["features"]:
        coords = feat["geometry"]["coordinates"]
        for poly in coords:
            pts = [(lon_to_x(lon, 0, mw), lat_to_y(lat, 0, mh))
                   for lon, lat in poly]
            ld.polygon(pts, fill=LAND, outline=LAND_EDGE)
    # graticule
    for lon in range(-150, 181, 30):
        gx = lon_to_x(lon, 0, mw)
        ld.line([(gx, 0), (gx, mh)], fill=(185, 210, 218), width=1)
    for lat in range(-30, 91, 30):
        gy = lat_to_y(lat, 0, mh)
        ld.line([(0, gy), (mw, gy)], fill=(185, 210, 218), width=1)
    d._image.paste(layer, (mx, my))
    d.rectangle([mx, my, mx + mw, my + mh], outline=RULE, width=1)

    pins = []
    placed = []  # label boxes (x0, y0, x1, y1)
    # Place labels top-to-bottom so dense clusters pack better.
    order = sorted(brief["pins"],
                   key=lambda p: (lat_to_y(p["lat"], my, mh),
                                  lon_to_x(p["lon"], mx, mw)))
    placed_pins = {}
    # Pass 1: draw all pin dots first, so no dot can cover a label.
    dots = []
    for pin in order:
        px = lon_to_x(pin["lon"], mx, mw)
        py = lat_to_y(pin["lat"], my, mh)
        col = REGION_COLOURS[pin["region"]]
        r = 7
        d.ellipse([px - r, py - r, px + r, py + r], fill=col,
                  outline=(255, 255, 255), width=2)
        dots.append((pin, px, py))
    # Pass 2: place and draw labels top-to-bottom.
    for pin, px, py in dots:
        label = f"{pin['n']}. {pin['place']}"

        def fits(box):
            if (box[0] < mx + 1 or box[2] > mx + mw - 1 or
                    box[1] < my + 1 or box[3] > my + mh - 1):
                return False
            # overlap only counts if the boxes intersect by more than 1px
            # in both axes (a 1px touch is not a visual collision)
            return not any(box[0] < o[2] - 1 and box[2] > o[0] + 1 and
                           box[1] < o[3] - 1 and box[3] > o[1] + 1
                           for o in placed)

        def search(tw):
            # candidate anchors: right, left, right-below, left-below,
            # above, below, right-above, left-above
            for dx, dy in ((12, -6), (-12 - tw, -6), (12, 8), (-12 - tw, 8),
                           (-tw / 2, -22), (-tw / 2, 10), (12, -20),
                           (-12 - tw, -20)):
                box = (px + dx, py + dy, px + dx + tw, py + dy + 12)
                if fits(box):
                    return box
            # wide scan: free slot up to 80px away vertically and up to
            # 70px horizontally, with a leader line back to the pin
            for dy in range(-80, 81, 12):
                for dx in (12, -12 - tw, 42, -42 - tw, 72, -72 - tw):
                    box = (px + dx, py - 6 + dy, px + dx + tw, py + 6 + dy)
                    if fits(box):
                        return box
            return None

        fnt = font(SANS_B, 10)
        tw = d.textlength(label, font=fnt)
        best = search(tw)
        if best is None:  # retry smaller
            fnt = font(SANS_B, 9)
            tw = d.textlength(label, font=fnt)
            best = search(tw)
        if best is None:
            # last resort: clamp right of the pin (verify_pins will flag it)
            lx = min(max(px + 12, mx + 1), mx + mw - tw - 1)
            ly = min(max(py - 6, my + 1), my + mh - 13)
            best = (lx, ly, lx + tw, ly + 12)
        lx, ly = best[0], best[1]
        placed.append(best)
        # leader line when the label is not directly beside its pin
        if abs(lx - (px + 12)) > 1 or abs(ly - (py - 6)) > 1:
            ex = lx if lx >= px else lx + tw
            d.line([(px, py), (ex, ly + 6)], fill=(120, 120, 120), width=1)
        d.text((lx, ly), label, font=fnt, fill=INK)
        placed_pins[pin["n"]] = {
            "n": pin["n"], "place": pin["place"], "x": round(px, 1),
            "y": round(py, 1), "label_x": round(lx, 1),
            "label_y": round(ly, 1), "label_w": round(tw, 1),
            "region": pin["region"]}
    pins = [placed_pins[p["n"]] for p in brief["pins"]]
    return pins


# ---------------------------------------------------------------- layout

def header_block(d, brief):
    f_top = font(SANS_B, 13)
    top = "ONE DAY OF WORLD NEWS, ONE PICTURE"
    d.text(((W - d.textlength(top, font=f_top)) / 2, 6), top, font=f_top,
           fill=INK)
    d.line([(MARGIN, 26), (W - MARGIN, 26)], fill=RULE, width=2)
    f_mast = font(SERIF_B, 46)
    mast = "THE WORLD IN ONE PAGE"
    d.text(((W - d.textlength(mast, font=f_mast)) / 2, 32), mast, font=f_mast,
           fill=INK)
    f_date = font(SANS, 19)
    dl = brief["date_line"]
    d.text(((W - d.textlength(dl, font=f_date)) / 2, 82), dl, font=f_date,
           fill=MUTED)
    d.line([(MARGIN, 108), (W - MARGIN, 108)], fill=RULE, width=2)
    return 114


def strip_boxes(d, brief, y):
    """THE DAY IN UTC (left) and THE DAY IN NUMBERS (right). Height 56.
    Both strips use two columns so five UTC events and six figures fit.
    UTC times are bare HH:MM (the header already says UTC)."""
    box_h = 56
    gap = 8
    w2 = (W - 2 * MARGIN - gap) // 2
    x_left, x_right = MARGIN, MARGIN + w2 + gap
    f_h = font(SANS_B, 12)
    f_t = font(SANS, 11)
    f_tb = font(SANS_B, 11)
    col_w = (w2 - 16 - 8) // 2
    # UTC strip: 5 events, 3 in the left column, 2 in the right
    d.rectangle([x_left, y, x_left + w2, y + box_h], fill=PAPER2,
                outline=RULE, width=1)
    d.text((x_left + 8, y + 4), "THE DAY IN UTC", font=f_h, fill=INK)
    for ci, chunk in enumerate((brief["utc_events"][:3],
                                brief["utc_events"][3:])):
        cx = x_left + 8 + ci * (col_w + 8)
        yy = y + 20
        for ev in chunk:
            d.text((cx, yy), ev["time"], font=f_tb, fill=INK)
            d.text((cx + 44, yy), ev["text"], font=f_t, fill=INK)
            yy += 12
    # Numbers strip: 6 figures, 3 rows x 2 columns
    d.rectangle([x_right, y, x_right + w2, y + box_h], fill=PAPER2,
                outline=RULE, width=1)
    d.text((x_right + 8, y + 4),
           "THE DAY IN NUMBERS  —  " + brief["numbers_label"],
           font=f_h, fill=INK)
    for ci, chunk in enumerate((brief["numbers"][:3], brief["numbers"][3:])):
        cx = x_right + 8 + ci * (col_w + 8)
        yy = y + 20
        for row in chunk:
            d.text((cx, yy),
                   f"{row['label']}  {row['value']}  {row['change']}",
                   font=f_t, fill=INK)
            yy += 12
    return y + box_h


def lead_card(d, story, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255), outline=RULE,
                width=1)
    ill_h = 80
    draw_motif(d, story.get("motif", "globe"), x + 1, y + 1, w - 2, ill_h)
    ty = y + ill_h + 8
    col = REGION_COLOURS[story["region"]]
    f_np = font(SANS_B, 13)
    d.text((x + 8, ty), f"{story['n']}. ", font=f_np, fill=INK)
    nx = x + 8 + d.textlength(f"{story['n']}. ", font=f_np)
    d.text((nx, ty), story["place"], font=f_np, fill=col)
    bw = badge(d, x + w - 92, ty + 1, story["status"])
    ty += 20
    lines, f_head = fit_lines(d, story["headline"], font(SANS_B, 16),
                              w - 16, 3)
    ty = draw_lines(d, x + 8, ty, lines, f_head, leading=1.15)
    ty += 4
    desc = " ".join(story["summary"])
    dlines, f_desc = fit_lines(d, desc, font(SANS, 12), w - 16, 3)
    draw_lines(d, x + 8, ty, dlines, f_desc, leading=1.2)


def grid_tile(d, story, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255), outline=RULE,
                width=1)
    draw_motif(d, story.get("motif", "globe"), x + 1, y + 1, w - 2, 22)
    ty = y + 27
    col = REGION_COLOURS[story["region"]]
    f_np = font(SANS_B, 11)
    d.text((x + 6, ty), f"{story['n']}. ", font=f_np, fill=INK)
    nx = x + 6 + d.textlength(f"{story['n']}. ", font=f_np)
    d.text((nx, ty), story["place"], font=f_np, fill=col)
    badge(d, x + w - 78, ty, story["status"])
    ty += 15
    lines, f_head = fit_lines(d, story["headline"], font(SANS_B, 12),
                              w - 12, 2)
    ty = draw_lines(d, x + 6, ty, lines, f_head, leading=1.12)
    desc = " ".join(story["summary"])
    dlines, f_desc = fit_lines(d, desc, font(SANS, 10), w - 12, 3)
    if len(dlines) > 3:
        # last-resort guard: never draw past the tile — trim whole words
        words = desc.split()
        while len(words) > 3:
            words = words[:-1]
            dlines, f_desc = fit_lines(d, " ".join(words) + " …",
                                       font(SANS, 10), w - 12, 3)
            if len(dlines) <= 3:
                break
    draw_lines(d, x + 6, ty, dlines[:3], f_desc, leading=1.1)


def also_on(d, brief, x, y, w, h):
    """ALSO ON: stories 19-35, one line each (number + coloured place +
    short headline), reading DOWN each column: 19-27 left, 28-35 right."""
    d.rectangle([x, y, x + w, y + h], fill=PAPER2, outline=RULE, width=1)
    f_h = font(SANS_B, 13)
    d.text((x + 8, y + 5), "ALSO ON", font=f_h, fill=INK)
    d.line([(x + 8, y + 24), (x + w - 8, y + 24)], fill=RULE, width=1)
    col_w = (w - 16 - 8) // 2
    items = brief["list"]
    half = 9  # first column items 19-27, second 28-35
    f_tx = font(SANS, 10)
    f_tb = font(SANS_B, 10)
    for ci, chunk in enumerate((items[:half], items[half:])):
        cx = x + 8 + ci * (col_w + 8)
        cy = y + 30
        for st in chunk:
            col = REGION_COLOURS.get(st["region"], INK)
            d.text((cx, cy), f"{st['n']}. ", font=f_tb, fill=INK)
            nx = cx + d.textlength(f"{st['n']}. ", font=f_tb)
            d.text((nx, cy), st["place"], font=f_tb, fill=col)
            hx = nx + d.textlength(st["place"], font=f_tb) + 4
            max_hw = cx + col_w - hx
            # truncate whole words until the headline fits (always shrinks)
            hwords = st["headline"].split()
            head = "— " + st["headline"]
            while (d.textlength(head, font=f_tx) > max_hw and
                   len(hwords) > 1):
                hwords = hwords[:-1]
                head = "— " + " ".join(hwords) + " …"
            d.text((hx, cy), head, font=f_tx, fill=INK)
            cy += 15


def date_check_strip(d, brief, y):
    h = 30
    d.rectangle([MARGIN, y, W - MARGIN, y + h], fill=(255, 252, 230),
                outline=RULE, width=1)
    f_h = font(SANS_B, 11)
    d.text((MARGIN + 8, y + 3), "DATE CHECK", font=f_h, fill=INK)
    f_t = font(SANS, 10)
    txt = "  ·  ".join(brief["date_check"])
    lines = wrap(d, txt, f_t, W - 2 * MARGIN - 110)
    draw_lines(d, MARGIN + 108, y + 3, lines[:2], f_t, leading=1.15)
    return y + h


def footer(d, brief, y):
    f_t = font(SANS, 10)
    txt = "Sources: " + "; ".join(brief["sources"]) + "  ·  All stories happened or were first reported on 7 December 2026 (any timezone)."
    lines = wrap(d, txt, f_t, W - 2 * MARGIN)
    draw_lines(d, MARGIN, y, lines, f_t, fill=MUTED, leading=1.2)


def legend_rows(d, x, y, w):
    """Two legend rows under the map: region colours, then badge meanings."""
    f_t = font(SANS, 10)
    cx = x
    cy = y
    for region, col in REGION_COLOURS.items():
        d.ellipse([cx, cy + 2, cx + 8, cy + 10], fill=col)
        d.text((cx + 11, cy), region, font=f_t, fill=INK)
        cx += 11 + int(d.textlength(region, font=f_t)) + 10
        if cx > x + w - 60:
            cx = x
            cy += 14
    cy += 16
    d.text((x, cy), "Badges:  ", font=font(SANS_B, 10), fill=INK)
    bx = x + 58
    for status in ("CONFIRMED", "OFFICIAL", "REPORTED"):
        bw = badge(d, bx, cy, status)
        bx += bw + 6
        note = {"CONFIRMED": "2+ outlets", "OFFICIAL": "on the record",
                "REPORTED": "one outlet"}[status]
        d.text((bx, cy + 1), note, font=f_t, fill=MUTED)
        bx += int(d.textlength(note, font=f_t)) + 14


def build(brief_path, out_path):
    with open(brief_path) as fh:
        brief = json.load(fh)
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    y = header_block(d, brief)
    y = strip_boxes(d, brief, y + 6)
    # leads
    y_leads = y + 8
    lead_h = 210
    gap = 6
    lw = (W - 2 * MARGIN - 2 * gap) // 3
    for i, st in enumerate(brief["leads"]):
        lead_card(d, st, MARGIN + i * (lw + gap), y_leads, lw, lead_h)
    # grid
    y_grid = y_leads + lead_h + 6
    tile_w = (W - 2 * MARGIN - 4 * gap) // 5
    tile_h = 102
    for idx, st in enumerate(brief["grid"]):
        r, c = divmod(idx, 5)
        grid_tile(d, st, MARGIN + c * (tile_w + gap),
                  y_grid + r * (tile_h + 4), tile_w, tile_h)
    # bottom: map + ALSO ON
    y_bot = y_grid + 3 * tile_h + 2 * 4 + 8
    bot_h = 236
    map_w = 500
    d.text((MARGIN, y_bot), "WHERE IT HAPPENED", font=font(SANS_B, 13),
           fill=INK)
    pins = draw_map(d, brief, MARGIN, y_bot + 20, map_w, bot_h - 66)
    legend_rows(d, MARGIN, y_bot + 20 + (bot_h - 66) + 6, map_w)
    also_on(d, brief, MARGIN + map_w + 8, y_bot, W - MARGIN - (MARGIN + map_w + 8),
            bot_h)
    y_dc = y_bot + bot_h + 6
    y_ft = date_check_strip(d, brief, y_dc) + 5
    footer(d, brief, y_ft)
    img.save(out_path, format="PNG", optimize=True)
    debug = {"pins": pins,
             "map": {"x": MARGIN, "y": y_bot + 20, "w": map_w,
                     "h": bot_h - 66}}
    # Debug output is best-effort: the grader runs on a read-only FS, so a
    # failed write here must not fail the render.
    try:
        with open(os.path.join(HERE, "pins_debug.json"), "w") as fh:
            json.dump(debug, fh, indent=1)
    except OSError:
        pass
    return out_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "entry.png")
    build(os.path.join(HERE, "brief.json"), out)
    print("wrote", out)
