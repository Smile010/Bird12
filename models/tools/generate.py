#!/usr/bin/env python3
"""Генератор набора 2D-моделей для ритм-игры с уворотами от фигур.

Все модели строятся из простой геометрии и сохраняются в SVG. Палитра,
размеры и хитбоксы задаются здесь, поэтому любую модель можно поправить
и пересобрать весь набор одной командой:

    python3 models/tools/generate.py     # SVG, manifest.json, palette.json, index.html, README.md
    node models/tools/render_png.mjs     # PNG-версии и preview.png (нужен Playwright)

Соглашения:
  * точка привязки (anchor) по умолчанию — центр картинки, вокруг неё вращают;
  * направленные модели (пули, ракеты, стрелки) смотрят вправо, по оси +X;
  * всё, что наносит урон, окрашено в «опасные» тёплые цвета палитры;
  * предупреждения (telegraph) урона не наносят — это подсказка перед ударом;
  * координаты хитбоксов указаны в пикселях относительно точки привязки.
"""
from __future__ import annotations

import html
import json
import math
import random
import shutil
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent

PALETTE = {
    "background": "#0B0D1A",
    "hazard": "#FF5A3C",
    "hazard_hot": "#FFC15E",
    "hazard_dark": "#B3242C",
    "white": "#FFF6EC",
    "player": "#4FF0D2",
    "player_violet": "#A890FF",
    "player_yellow": "#FFE066",
    "player_blue": "#5CA8FF",
    "moon": "#DDE2FF",
    "moon_shade": "#9EA6D8",
    "moon_dark": "#5B6399",
    "neutral": "#232848",
    "neutral_light": "#434A7E",
    "ui": "#A890FF",
}

BG = PALETTE["background"]
H = PALETTE["hazard"]
HOT = PALETTE["hazard_hot"]
HD = PALETTE["hazard_dark"]
W = PALETTE["white"]
PL = PALETTE["player"]
MOON = PALETTE["moon"]
MOON_SHADE = PALETTE["moon_shade"]
MOON_DARK = PALETTE["moon_dark"]
NEU = PALETTE["neutral"]
NEU_L = PALETTE["neutral_light"]
UI = PALETTE["ui"]

CATEGORIES = {
    "celestial": ("Небесные тела", "Луны во всех фазах, солнце, кометы, метеоры. Декор и крупные атаки."),
    "particles": ("Частицы — маленькие атаки", "Пули, осколки, ноты и другие мелкие снаряды, которые летят пачками."),
    "attacks": ("Атаки", "Лазеры, стены, шипы, пилы, волны, взрывы. У многих есть пара «предупреждение → удар»."),
    "bosses": ("Боссы", "Геометрические детали для сборки боссов: ядра, оболочки, руки, приспешники."),
    "player": ("Игрок", "Фигуры игрока, цвета для кооператива и состояния: урон, щит, призрак, рывок."),
    "fx": ("Эффекты", "Свечения, вспышки, искры, полосы. Урона не наносят."),
    "ui": ("Интерфейс", "Здоровье, такт, прогресс уровня, контрольные точки, узлы карты уровней."),
}

ANIMATION_TAGS = ["spin", "pulse", "expand", "blink", "twinkle", "flicker"]

# ---------------------------------------------------------------------------
# SVG-примитивы


def n(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _attrs(kw: dict) -> str:
    parts = []
    for key, val in kw.items():
        if val is None:
            continue
        key = key.rstrip("_").replace("_", "-")
        if isinstance(val, float):
            val = n(val)
        parts.append(f'{key}="{val}"')
    return (" " + " ".join(parts)) if parts else ""


def flatten(items):
    for it in items:
        if isinstance(it, (list, tuple)):
            yield from flatten(it)
        elif it:
            yield it


def pts(points) -> str:
    return " ".join(f"{n(x)},{n(y)}" for x, y in points)


def circle(cx, cy, r, **kw):
    return f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}"{_attrs(kw)}/>'


def ellipse(cx, cy, rx, ry, **kw):
    return f'<ellipse cx="{n(cx)}" cy="{n(cy)}" rx="{n(rx)}" ry="{n(ry)}"{_attrs(kw)}/>'


def rect(x, y, w, h, **kw):
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"{_attrs(kw)}/>'


def line(x1, y1, x2, y2, **kw):
    return f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}"{_attrs(kw)}/>'


def poly(points, **kw):
    return f'<polygon points="{pts(points)}"{_attrs(kw)}/>'


def polyline(points, **kw):
    kw.setdefault("fill", "none")
    return f'<polyline points="{pts(points)}"{_attrs(kw)}/>'


def path(d, **kw):
    return f'<path d="{d}"{_attrs(kw)}/>'


def group(*children, **kw):
    return f"<g{_attrs(kw)}>" + "".join(flatten(children)) + "</g>"


def _stops(items):
    return "".join(
        f'<stop offset="{n(o)}" stop-color="{c}" stop-opacity="{n(a)}"/>' for o, c, a in items
    )


def radial(gid, *items, units=None, cx=0.5, cy=0.5, r=0.5, fx=None, fy=None):
    a = _attrs(dict(gradientUnits=units, cx=float(cx), cy=float(cy), r=float(r),
                    fx=None if fx is None else float(fx), fy=None if fy is None else float(fy)))
    return f'<defs><radialGradient id="{gid}"{a}>{_stops(items)}</radialGradient></defs>'


def linear(gid, x1, y1, x2, y2, *items):
    a = _attrs(dict(x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2)))
    return f'<defs><linearGradient id="{gid}"{a}>{_stops(items)}</linearGradient></defs>'


def glow(gid, cx, cy, r, color, alpha=0.5, inner=0.0):
    """Мягкое свечение: радиальный градиент от цвета к прозрачности."""
    if inner:
        items = [(0, color, alpha), (inner, color, alpha), (1, color, 0)]
    else:
        items = [(0, color, alpha), (0.45, color, alpha * 0.55), (1, color, 0)]
    return [radial(gid, *items), circle(cx, cy, r, fill=f"url(#{gid})")]


# ---------------------------------------------------------------------------
# Геометрия


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def regular(cx, cy, r, sides, rot=-90.0):
    return [polar(cx, cy, r, rot + i * 360 / sides) for i in range(sides)]


def star(cx, cy, ro, ri, points, rot=-90.0):
    return [polar(cx, cy, ro if i % 2 == 0 else ri, rot + i * 180 / points) for i in range(points * 2)]


def blob(cx, cy, r, count, seed, jitter=0.3):
    rng = random.Random(seed)
    step = 360 / count
    return [polar(cx, cy, r * (1 - jitter * rng.random()), i * step + rng.uniform(-0.3, 0.3) * step)
            for i in range(count)]


def rotate_points(points, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in points]


def p2(p):
    return f"{n(p[0])},{n(p[1])}"


def arc_band(cx, cy, r_out, r_in, a0, a1):
    """Кольцевой сектор от угла a0 до a1 (градусы, по часовой стрелке)."""
    large = 1 if (a1 - a0) % 360 > 180 else 0
    o0, o1 = polar(cx, cy, r_out, a0), polar(cx, cy, r_out, a1)
    i1, i0 = polar(cx, cy, r_in, a1), polar(cx, cy, r_in, a0)
    return (f"M{p2(o0)} A{n(r_out)} {n(r_out)} 0 {large} 1 {p2(o1)} "
            f"L{p2(i1)} A{n(r_in)} {n(r_in)} 0 {large} 0 {p2(i0)} Z")


def arc_path(cx, cy, r, a0, a1):
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{p2(polar(cx, cy, r, a0))} A{n(r)} {n(r)} 0 {large} 1 {p2(polar(cx, cy, r, a1))}"


def wedge(cx, cy, r, a0, a1):
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{n(cx)},{n(cy)} L{p2(polar(cx, cy, r, a0))} A{n(r)} {n(r)} 0 {large} 1 {p2(polar(cx, cy, r, a1))} Z"


def phase_path(cx, cy, R, k):
    """Освещённая часть диска (свет слева). k=-1 новолуние, 0 половина, 1 полнолуние."""
    d = f"M{n(cx)},{n(cy - R)} A{n(R)} {n(R)} 0 0 0 {n(cx)},{n(cy + R)} "
    if abs(k) < 1e-6:
        return d + f"L{n(cx)},{n(cy - R)} Z"
    sweep = 1 if k < 0 else 0
    return d + f"A{n(abs(k) * R)} {n(R)} 0 0 {sweep} {n(cx)},{n(cy - R)} Z"


def phase_outline(cx, cy, R, k, steps=12):
    out = [polar(cx, cy, R, 270 - 180 * i / steps) for i in range(steps + 1)]
    for i in range(1, steps):
        y = R - 2 * R * i / steps
        out.append((cx + k * math.sqrt(max(0.0, R * R - y * y)), cy + y))
    return out


def shape_glow(d, color=H, width=28):
    """Свечение по контуру фигуры (без фильтров, поэтому работает в любом движке)."""
    return [path(d, fill="none", stroke=color, stroke_opacity=0.1, stroke_width=width, stroke_linejoin="round"),
            path(d, fill="none", stroke=color, stroke_opacity=0.18, stroke_width=width / 2, stroke_linejoin="round")]


def clip_to_rect(points, x0, y0, x1, y1):
    """Обрезка многоугольника прямоугольником (Сазерленд — Ходжмен)."""
    def clip(pts_, inside, cross):
        out = []
        for i, cur in enumerate(pts_):
            prev = pts_[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
        return out

    def at_x(x):
        return lambda a, b: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))

    def at_y(y):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]), y)

    for inside, cross in [(lambda p: p[0] >= x0, at_x(x0)), (lambda p: p[0] <= x1, at_x(x1)),
                          (lambda p: p[1] >= y0, at_y(y0)), (lambda p: p[1] <= y1, at_y(y1))]:
        points = clip(points, inside, cross)
        if not points:
            break
    return points


def stripes(x0, x1, y0, y1, period, width, opacity, color=H):
    """Наклонные полосы, обрезанные по прямоугольнику x0..x1, y0..y1."""
    hgt = y1 - y0
    out = []
    x = x0 - hgt
    while x < x1 + hgt:
        part = clip_to_rect([(x, y0), (x + width, y0), (x + width - hgt, y1), (x - hgt, y1)], x0, y0, x1, y1)
        if len(part) >= 3:
            out.append(poly(part, fill=color, fill_opacity=opacity))
        x += period
    return out


# ---------------------------------------------------------------------------
# Хитбоксы (задаются в координатах картинки, в манифест пишутся относительно anchor)


def hb_circle(r, x=None, y=None):
    return {"type": "circle", "r": r, "x": x, "y": y}


def hb_rect(w, h, x=None, y=None, angle=0):
    return {"type": "rect", "w": w, "h": h, "x": x, "y": y, "angle": angle}


def hb_ring(r, thickness, arc=None, x=None, y=None):
    d = {"type": "ring", "r": r, "thickness": thickness, "x": x, "y": y}
    if arc:
        d["arc"] = list(arc)
    return d


def hb_sector(r, a0, a1, x=None, y=None):
    return {"type": "sector", "r": r, "arc": [a0, a1], "x": x, "y": y}


def hb_poly(points):
    return {"type": "poly", "points": [list(p) for p in points]}


def hb_polyline(points, thickness):
    return {"type": "polyline", "thickness": thickness, "points": [list(p) for p in points]}


def finalize_hitbox(shapes, ax, ay):
    if not shapes:
        return None
    out = []
    for s in shapes:
        s = dict(s)
        if "points" in s:
            s["points"] = [[round(x - ax, 1), round(y - ay, 1)] for x, y in s["points"]]
        else:
            s["x"] = 0 if s.get("x") is None else round(s["x"] - ax, 1)
            s["y"] = 0 if s.get("y") is None else round(s["y"] - ay, 1)
            if s.get("angle", None) == 0:
                s.pop("angle")
        out.append(s)
    return out


# ---------------------------------------------------------------------------
# Реестр моделей

REGISTRY: list[dict] = []


def model(category, name, w, h, desc, *, harmful=False, hitbox=None, tags=(), anchor=(0.5, 0.5)):
    def deco(fn):
        REGISTRY.append(dict(category=category, name=name, w=w, h=h, desc=desc, harmful=harmful,
                             hitbox=hitbox, tags=list(tags), anchor=list(anchor), fn=fn))
        return fn
    return deco


# ===========================================================================
# НЕБЕСНЫЕ ТЕЛА
# ===========================================================================

MOON_CRATERS = [(-30, -22, 16), (24, -38, 10), (30, 18, 20), (-22, 34, 11), (-52, 4, 8),
                (2, -4, 6), (56, -10, 6), (-4, 62, 7), (-56, -32, 6), (-40, -56, 5)]


def crater_visible(x, y, r, R, k):
    if math.hypot(x, y) + r > R - 2:
        return False
    if k >= 1:
        return True
    for i in range(12):
        px = x + (r + 2) * math.cos(i * math.pi / 6)
        py = y + (r + 2) * math.sin(i * math.pi / 6)
        if py * py >= R * R or px > k * math.sqrt(R * R - py * py):
            return False
    return True


def moon_model(k=1.0, rot=-20.0, hazard=False, R=92.0, size=256):
    c = size / 2
    if hazard:
        light, mid, shade, dark, halo = HOT, H, HD, HD, H
    else:
        light, mid, shade, dark, halo = W, MOON, MOON_SHADE, MOON_DARK, MOON
    alpha = (0.42 if hazard else 0.26) * (1 if k >= 1 else 0.6)
    out = glow("halo", c, c, R * 1.38, halo, alpha=alpha, inner=0.7)
    out.append(radial("surface", (0, light, 1), (0.55, mid, 1), (1, shade, 1), units="userSpaceOnUse",
                      cx=c, cy=c, r=R, fx=c - R * 0.34, fy=c - R * 0.38))
    body = []
    if k >= 1:
        body.append(circle(c, c, R, fill="url(#surface)"))
    else:
        body.append(circle(c, c, R, fill=dark, fill_opacity=0.3, stroke=shade, stroke_opacity=0.35,
                           stroke_width=1.5))
        body.append(path(phase_path(c, c, R, k), fill="url(#surface)"))
    s = R / 92
    for x, y, r in MOON_CRATERS:
        x, y, r = x * s, y * s, r * s
        if crater_visible(x, y, r, R, k):
            body.append(circle(c + x, c + y, r, fill=dark, fill_opacity=0.32, stroke=shade,
                               stroke_opacity=0.6, stroke_width=2))
    out.append(group(body, transform=f"rotate({n(rot)} {n(c)} {n(c)})") if rot else group(body))
    return out


model("celestial", "moon_full", 256, 256, "Полная луна с кратерами и мягким ореолом. Фон или основа для атак.",
      tags=["decor", "twinkle"])(lambda: moon_model(k=1, rot=0))
model("celestial", "moon_gibbous", 256, 256, "Растущая луна (почти полная).",
      tags=["decor"])(lambda: moon_model(k=0.5))
model("celestial", "moon_half", 256, 256, "Половина луны, неосвещённая часть едва видна.",
      tags=["decor"])(lambda: moon_model(k=0))
model("celestial", "moon_crescent", 256, 256, "Лунный серп.",
      tags=["decor"])(lambda: moon_model(k=-0.55))
model("celestial", "moon_thin_crescent", 256, 256, "Тонкий молодой месяц.",
      tags=["decor"])(lambda: moon_model(k=-0.82))


@model("celestial", "moon_hazard", 256, 256,
       "Раскалённая луна с трещинами. Катится или падает на игрока как крупная атака.",
       harmful=True, hitbox=[hb_circle(92)], tags=["spin"])
def _moon_hazard():
    out = moon_model(k=1, rot=0, hazard=True)
    c = 128
    cracks = [[(c - 10, c - 6), (c - 34, c - 20), (c - 54, c - 14)],
              [(c - 10, c - 6), (c + 6, c + 28), (c - 4, c + 58)],
              [(c - 10, c - 6), (c + 30, c - 18), (c + 58, c - 42)],
              [(c + 6, c + 28), (c + 42, c + 40)]]
    for cr in cracks:
        out.append(polyline(cr, stroke=HOT, stroke_width=3.5, stroke_linecap="round", stroke_linejoin="round"))
        out.append(polyline(cr, stroke=W, stroke_width=1.2, stroke_opacity=0.85, stroke_linecap="round",
                            stroke_linejoin="round"))
    return out


_SICKLE = phase_outline(128, 128, 92, -0.5)


@model("celestial", "moon_sickle", 256, 256, "Опасный лунный серп: вращается и летит через арену.",
       harmful=True, hitbox=[hb_poly(_SICKLE)], tags=["spin"])
def _moon_sickle():
    out = shape_glow(phase_path(128, 128, 92, -0.5))
    out.append(radial("surface", (0, HOT, 1), (0.6, H, 1), (1, HD, 1), units="userSpaceOnUse",
                      cx=128, cy=128, r=92, fx=70, fy=90))
    out.append(path(phase_path(128, 128, 92, -0.5), fill="url(#surface)", stroke=HOT, stroke_width=2.5,
                    stroke_linejoin="round"))
    out.append(path(arc_path(128, 128, 80, 125, 235), fill="none", stroke=W, stroke_opacity=0.55,
                    stroke_width=1.5, stroke_linecap="round"))
    return out


@model("celestial", "moon_eclipse", 256, 256, "Затмение: тёмный диск с огненной короной. Фон для фазы босса.",
       tags=["decor", "pulse"])
def _moon_eclipse():
    out = [radial("corona", (0, HOT, 0.95), (0.68, HOT, 0.95), (0.78, H, 0.55), (1, H, 0)),
           circle(128, 128, 128, fill="url(#corona)"),
           circle(128, 128, 88, fill="#14173A")]
    for x, y, r in MOON_CRATERS[:6]:
        out.append(circle(128 + x * 0.95, 128 + y * 0.95, r * 0.95, fill="#1E2250"))
    out.append(circle(128, 128, 88, fill="none", stroke=W, stroke_width=2.5, stroke_opacity=0.9))
    return out


def moon_fragment(seed):
    rng = random.Random(seed * 13)
    out = [radial("surface", (0, W, 1), (0.6, MOON, 1), (1, MOON_SHADE, 1), units="userSpaceOnUse",
                  cx=48, cy=48, r=40, fx=36, fy=32),
           poly(blob(48, 48, 40, 6, seed, jitter=0.45), fill="url(#surface)", stroke=MOON_DARK,
                stroke_width=2.5, stroke_linejoin="round")]
    x, y = polar(48, 48, rng.uniform(4, 12), rng.uniform(0, 360))
    out.append(circle(x, y, rng.uniform(5, 8), fill=MOON_DARK, fill_opacity=0.35, stroke=MOON_SHADE,
                      stroke_width=1.5))
    return out


for _i in range(1, 4):
    model("celestial", f"moon_fragment_{_i}", 96, 96, "Обломок разбитой луны (декор после взрыва).",
          tags=["decor", "spin"])(lambda s=_i: moon_fragment(s + 40))


@model("celestial", "sun_flare", 256, 256, "Солнце с лучами. Пульсирует в такт и обжигает при касании.",
       harmful=True, hitbox=[hb_circle(62)], tags=["spin", "pulse"])
def _sun():
    out = glow("glow", 128, 128, 128, H, alpha=0.5, inner=0.42)
    for i in range(12):
        a = i * 30
        tip, half = (124, 9) if i % 2 == 0 else (100, 7)
        out.append(poly([polar(128, 128, 56, a - half), polar(128, 128, tip, a), polar(128, 128, 56, a + half)],
                        fill=H if i % 2 == 0 else HOT, stroke=HOT, stroke_width=1.5, stroke_linejoin="round"))
    out.append(radial("disc", (0, W, 1), (0.45, HOT, 1), (1, H, 1)))
    out.append(circle(128, 128, 62, fill="url(#disc)"))
    out.append(circle(128, 128, 46, fill="none", stroke=W, stroke_opacity=0.5, stroke_width=2))
    return out


@model("celestial", "planet_ringed", 256, 256, "Планета с кольцом. Фоновый объект.", tags=["decor"])
def _planet():
    c = 128

    def ring(front):
        d1 = f"M{c + 118},{c} A118 30 0 0 1 {c - 118},{c}" if front else f"M{c - 118},{c} A118 30 0 0 1 {c + 118},{c}"
        d2 = f"M{c + 98},{c} A98 24 0 0 1 {c - 98},{c}" if front else f"M{c - 98},{c} A98 24 0 0 1 {c + 98},{c}"
        return [path(d1, fill="none", stroke=NEU_L, stroke_width=10, stroke_linecap="round"),
                path(d2, fill="none", stroke=UI, stroke_opacity=0.6, stroke_width=4, stroke_linecap="round")]

    out = glow("glow", c, c, 128, UI, alpha=0.22, inner=0.4)
    out.append(radial("body", (0, "#D4CCFF", 1), (0.6, UI, 1), (1, NEU_L, 1), fx=0.35, fy=0.3))
    out.append(group(ring(False), circle(c, c, 62, fill="url(#body)"),
                     path(f"M{c - 60},{c + 14} Q{c},{c + 30} {c + 60},{c + 14}", fill="none", stroke=NEU_L,
                          stroke_opacity=0.5, stroke_width=6),
                     ring(True), transform=f"rotate(-18 {c} {c})"))
    return out


@model("celestial", "star_4point", 64, 64, "Четырёхлучевая звезда-блик для фона.", tags=["decor", "twinkle"])
def _star4():
    out = glow("glow", 32, 32, 32, W, alpha=0.45)
    out.append(poly(star(32, 32, 30, 5, 4), fill=W))
    out.append(poly(star(32, 32, 14, 4, 4, rot=-45), fill=W, fill_opacity=0.6))
    return out


@model("celestial", "star_5point", 64, 64, "Пятиконечная звезда для фона.", tags=["decor", "twinkle"])
def _star5():
    out = glow("glow", 32, 32, 32, MOON, alpha=0.35)
    out.append(poly(star(32, 32, 28, 12, 5), fill=MOON, stroke=W, stroke_width=2, stroke_linejoin="round"))
    return out


@model("celestial", "comet", 256, 96, "Комета с хвостом, летит вправо. Опасна только голова.",
       harmful=True, hitbox=[hb_circle(18, 200, 48)], tags=["directional"])
def _comet():
    out = [linear("tail", 0, 0, 1, 0, (0, H, 0), (0.65, H, 0.55), (1, HOT, 0.95)),
           poly([(200, 28), (30, 44), (8, 48), (30, 52), (200, 68)], fill="url(#tail)"),
           linear("core", 0, 0, 1, 0, (0, W, 0), (1, W, 0.9)),
           poly([(200, 40), (70, 47), (60, 48), (70, 49), (200, 56)], fill="url(#core)")]
    out += glow("glow", 200, 48, 40, H, alpha=0.6, inner=0.45)
    out += [circle(200, 48, 18, fill=H, stroke=HOT, stroke_width=2), circle(200, 48, 9, fill=W)]
    return out


def meteor(seed):
    rng = random.Random(seed * 7)
    out = glow("glow", 48, 48, 48, H, alpha=0.45, inner=0.7)
    out.append(radial("rock", (0, HOT, 1), (0.6, H, 1), (1, HD, 1), units="userSpaceOnUse",
                      cx=48, cy=48, r=40, fx=36, fy=34))
    out.append(poly(blob(48, 48, 40, 9, seed, jitter=0.28), fill="url(#rock)", stroke=HD, stroke_width=3,
                    stroke_linejoin="round"))
    for _ in range(3):
        x, y = polar(48, 48, rng.uniform(6, 20), rng.uniform(0, 360))
        out.append(circle(x, y, rng.uniform(4, 8), fill=HD, fill_opacity=0.5))
    return out


for _i in range(1, 4):
    model("celestial", f"meteor_{_i}", 96, 96, "Раскалённый метеор неправильной формы. Падает и вращается.",
          harmful=True, hitbox=[hb_circle(34)], tags=["spin"])(lambda s=_i: meteor(s))


@model("celestial", "black_hole", 256, 256, "Чёрная дыра с аккреционным диском. Фон или центр притяжения.",
       tags=["decor", "spin"])
def _black_hole():
    out = [radial("disk", (0, UI, 0), (0.38, UI, 0), (0.46, W, 0.85), (0.56, UI, 0.7), (0.75, PL, 0.22), (1, PL, 0)),
           circle(128, 128, 128, fill="url(#disk)")]
    for i, (r0, r1, a0, a1, op) in enumerate([(66, 80, -20, 120, 0.75), (84, 96, 160, 300, 0.55),
                                              (70, 76, 200, 330, 0.6)]):
        out.append(path(arc_band(128, 128, r1, r0, a0, a1), fill=W if i == 0 else UI, fill_opacity=op))
    out += [circle(128, 128, 56, fill="#05060D"),
            circle(128, 128, 57, fill="none", stroke=W, stroke_width=2.5, stroke_opacity=0.9)]
    return out


# ===========================================================================
# ЧАСТИЦЫ — маленькие атаки
# ===========================================================================

ORB_GLOW = radial("orbGlow", (0, H, 0.6), (0.5, H, 0.6), (1, H, 0))


def orb_at(x, y, core, glow_r=None, ring=False):
    out = [circle(x, y, glow_r or core * 2, fill="url(#orbGlow)"), circle(x, y, core, fill=H)]
    if ring:
        out.append(circle(x, y, core * 0.72, fill="none", stroke=HOT, stroke_width=max(1.5, core * 0.1)))
    out.append(circle(x, y, core * 0.46, fill=W))
    return out


model("particles", "orb_small", 32, 32, "Маленькая светящаяся пуля — основной снаряд.",
      harmful=True, hitbox=[hb_circle(7)], tags=["bullet"])(lambda: [ORB_GLOW, orb_at(16, 16, 8)])
model("particles", "orb_medium", 64, 64, "Средняя пуля.",
      harmful=True, hitbox=[hb_circle(13)], tags=["bullet"])(lambda: [ORB_GLOW, orb_at(32, 32, 15, glow_r=32)])
model("particles", "orb_large", 128, 128, "Крупный шар; при ударе распадается на мелкие пули.",
      harmful=True, hitbox=[hb_circle(29)], tags=["bullet", "pulse"])(lambda: [ORB_GLOW, orb_at(64, 64, 32, ring=True)])

PELLET = dict(fill=H, stroke=HOT, stroke_width=2.5, stroke_linejoin="round")


def pellet(shape):
    out = glow("glow", 16, 16, 16, H, alpha=0.35)
    if shape == "round":
        out.append(circle(16, 16, 10, **PELLET))
    elif shape == "square":
        out.append(rect(7, 7, 18, 18, rx=3, **PELLET))
    elif shape == "diamond":
        out.append(poly([(16, 3), (29, 16), (16, 29), (3, 16)], **PELLET))
    elif shape == "triangle":
        out.append(poly(regular(16, 16, 13, 3, rot=0), **PELLET))
    elif shape == "hex":
        out.append(poly(regular(16, 16, 12, 6, rot=0), **PELLET))
    out.append(circle(16, 16, 3, fill=W))
    return out


for _shape, _desc, _hb, _tags in [
    ("round", "Круглая «твёрдая» пуля с ободком.", hb_circle(10), ["bullet"]),
    ("square", "Квадратная пуля.", hb_rect(18, 18), ["bullet", "spin"]),
    ("diamond", "Ромбовидная пуля.", hb_circle(9), ["bullet", "spin"]),
    ("triangle", "Треугольная пуля, остриё смотрит по направлению полёта.", hb_circle(8), ["bullet", "directional"]),
    ("hex", "Шестиугольная пуля.", hb_circle(10), ["bullet", "spin"]),
]:
    model("particles", f"pellet_{_shape}", 32, 32, _desc, harmful=True, hitbox=[_hb],
          tags=_tags)(lambda s=_shape: pellet(s))


@model("particles", "spark", 32, 32, "Искра: крошечный быстрый снаряд.", harmful=True,
       hitbox=[hb_circle(4)], tags=["bullet", "twinkle"])
def _spark():
    out = glow("glow", 16, 16, 16, H, alpha=0.5)
    out += [poly(star(16, 16, 15, 3.2, 4), fill=HOT), circle(16, 16, 2.5, fill=W)]
    return out


SHARD_GRAD = linear("shard", 0, 0, 1, 0, (0, H, 1), (1, HOT, 1))
for _i, _pts in enumerate([[(46, 24), (6, 13), (14, 24), (6, 35)],
                           [(46, 24), (4, 18), (4, 30)],
                           [(46, 22), (8, 12), (16, 26), (4, 34)]], start=1):
    model("particles", f"shard_{_i}", 48, 48, "Острый осколок, летит остриём вперёд.", harmful=True,
          hitbox=[hb_rect(34, 10, 28, 24)], tags=["bullet", "directional"])(
        lambda p=_pts: [SHARD_GRAD, poly(p, fill="url(#shard)", stroke=HOT, stroke_opacity=0.8, stroke_width=1.5,
                                         stroke_linejoin="round")])


@model("particles", "needle", 64, 16, "Игла: длинный тонкий снаряд для быстрых очередей.", harmful=True,
       hitbox=[hb_rect(56, 6)], tags=["bullet", "directional"])
def _needle():
    return [SHARD_GRAD, poly([(63, 8), (22, 2), (1, 8), (22, 14)], fill="url(#shard)"),
            line(10, 8, 56, 8, stroke=W, stroke_width=1.5, stroke_opacity=0.85)]


@model("particles", "ring_bullet", 48, 48, "Пуля-кольцо.", harmful=True, hitbox=[hb_circle(20)],
       tags=["bullet", "pulse"])
def _ring_bullet():
    return [circle(24, 24, 17, fill="none", stroke=H, stroke_opacity=0.3, stroke_width=12),
            circle(24, 24, 17, fill="none", stroke=H, stroke_width=6),
            circle(24, 24, 17, fill="none", stroke=W, stroke_width=1.5, stroke_opacity=0.9)]


@model("particles", "star_bullet", 48, 48, "Звезда-пуля, вращается в полёте.", harmful=True,
       hitbox=[hb_circle(14)], tags=["bullet", "spin"])
def _star_bullet():
    out = glow("glow", 24, 24, 24, H, alpha=0.4)
    out += [poly(star(24, 24, 22, 9.5, 5), **PELLET), circle(24, 24, 4, fill=W)]
    return out


@model("particles", "arrow_bullet", 48, 48, "Стрела-пуля.", harmful=True, hitbox=[hb_rect(40, 14)],
       tags=["bullet", "directional"])
def _arrow_bullet():
    out = glow("glow", 24, 24, 24, H, alpha=0.35)
    out.append(poly([(46, 24), (26, 8), (26, 18), (4, 18), (4, 30), (26, 30), (26, 40)], fill=H, stroke=HOT,
                    stroke_width=2, stroke_linejoin="round"))
    return out


@model("particles", "plus_bullet", 40, 40, "Пуля-крестик.", harmful=True, hitbox=[hb_circle(12)],
       tags=["bullet", "spin"])
def _plus_bullet():
    out = glow("glow", 20, 20, 20, H, alpha=0.35)
    out.append(poly([(14, 2), (26, 2), (26, 14), (38, 14), (38, 26), (26, 26), (26, 38), (14, 38), (14, 26),
                     (2, 26), (2, 14), (14, 14)], fill=H, stroke=HOT, stroke_width=2, stroke_linejoin="round"))
    out.append(circle(20, 20, 3.5, fill=W))
    return out


@model("particles", "note_bullet", 48, 48, "Пуля-нота: летит в ритм музыки.", harmful=True,
       hitbox=[hb_circle(12)], tags=["bullet", "pulse"])
def _note_bullet():
    out = glow("glow", 24, 26, 24, H, alpha=0.35)
    out += [ellipse(17, 35, 9, 6.5, transform="rotate(-22 17 35)", **PELLET),
            rect(23, 8, 4, 28, fill=H, stroke=HOT, stroke_width=1.5),
            path("M27,8 C36,12 41,19 36,30 C35,23 31,19 27,18 Z", fill=H, stroke=HOT, stroke_width=1.5,
                 stroke_linejoin="round")]
    return out


@model("particles", "double_note_bullet", 64, 64, "Двойная нота (две восьмые).", harmful=True,
       hitbox=[hb_circle(22)], tags=["bullet", "pulse"])
def _double_note():
    out = glow("glow", 32, 32, 32, H, alpha=0.35)
    out += [poly([(22.5, 14), (54.5, 8), (54.5, 16), (22.5, 22)], fill=H, stroke=HOT, stroke_width=1.5,
                 stroke_linejoin="round"),
            rect(22.5, 14, 4, 34, fill=H, stroke=HOT, stroke_width=1.5),
            rect(50.5, 8, 4, 34, fill=H, stroke=HOT, stroke_width=1.5),
            ellipse(17, 48, 8.5, 6, transform="rotate(-22 17 48)", **PELLET),
            ellipse(45, 42, 8.5, 6, transform="rotate(-22 45 42)", **PELLET)]
    return out


@model("particles", "crescent_bullet", 48, 48, "Пуля-полумесяц, выпуклой стороной вперёд.", harmful=True,
       hitbox=[hb_circle(14)], tags=["bullet", "directional"])
def _crescent_bullet():
    out = glow("glow", 24, 24, 24, H, alpha=0.35)
    out.append(path(phase_path(24, 24, 19, -0.45), fill=H, stroke=HOT, stroke_width=1.5,
                    stroke_linejoin="round", transform="rotate(180 24 24)"))
    return out


@model("particles", "streak", 64, 16, "Светящийся росчерк — быстрая пуля с шлейфом.", harmful=True,
       hitbox=[hb_circle(5, 58, 8)], tags=["bullet", "directional"])
def _streak():
    return [linear("tail", 0, 0, 1, 0, (0, H, 0), (0.7, H, 0.8), (1, HOT, 1)),
            rect(0, 4, 64, 8, rx=4, fill="url(#tail)"), circle(58, 8, 5, fill=W)]


@model("particles", "bubble", 48, 48, "Полупрозрачный пузырь-пуля.", harmful=True, hitbox=[hb_circle(20)],
       tags=["bullet", "pulse"])
def _bubble():
    return [circle(24, 24, 20, fill=H, fill_opacity=0.18, stroke=H, stroke_width=2.5),
            path(arc_path(24, 24, 14, 200, 250), fill="none", stroke=W, stroke_width=2.5, stroke_opacity=0.8,
                 stroke_linecap="round")]


for _i in range(1, 5):
    model("particles", f"debris_{_i}", 24, 24, "Мелкий обломок после взрыва (без урона).",
          tags=["fx", "spin"])(lambda s=_i: [poly(blob(12, 12, 10, 3 + s % 3, s * 5, jitter=0.5), fill=HOT,
                                                  fill_opacity=0.85)])


# ===========================================================================
# АТАКИ
# ===========================================================================

DASH = dict(stroke=H, stroke_width=2.5, stroke_opacity=0.85, stroke_dasharray="18 12")


def beam_telegraph(w, h, band):
    y0 = (h - band) / 2
    y1 = y0 + band
    return [rect(0, y0, w, band, fill=H, fill_opacity=0.1),
            stripes(0, w, y0, y1, period=48, width=14, opacity=0.12),
            line(0, y0, w, y0, **DASH), line(0, y1, w, y1, **DASH)]


def beam_active(w, h, body, core, glow_h, gid="beamGlow", with_def=True):
    c = h / 2
    out = []
    if with_def:
        out.append(linear(gid, 0, 0, 0, 1, (0, H, 0), (0.3, H, 0.4), (0.5, H, 0.75), (0.7, H, 0.4), (1, H, 0)))
    out += [rect(0, c - glow_h / 2, w, glow_h, fill=f"url(#{gid})"),
            rect(0, c - body / 2, w, body, fill=H),
            rect(0, c - body * 0.32, w, body * 0.64, fill=HOT, fill_opacity=0.55),
            rect(0, c - core / 2, w, core, rx=core / 2, fill=W),
            line(0, c - body / 2, w, c - body / 2, stroke=HOT, stroke_width=1.5, stroke_opacity=0.9),
            line(0, c + body / 2, w, c + body / 2, stroke=HOT, stroke_width=1.5, stroke_opacity=0.9)]
    return out


model("attacks", "laser_telegraph", 512, 64,
      "Предупреждение о лазере: пунктирная полоса там, где через такт ударит луч. Тянется по ширине.",
      tags=["telegraph", "blink", "stretch-x"])(lambda: beam_telegraph(512, 64, 40))
model("attacks", "laser_active", 512, 64, "Лазерный луч: белое ядро, огненные края, свечение. Тянется по ширине.",
      harmful=True, hitbox=[hb_rect(512, 28)], tags=["beam", "flicker", "stretch-x"])(
    lambda: beam_active(512, 64, 28, 8, 64))
model("attacks", "laser_thick_telegraph", 512, 192, "Предупреждение о толстом лазере.",
      tags=["telegraph", "blink", "stretch-x"])(lambda: beam_telegraph(512, 192, 144))
model("attacks", "laser_thick_active", 512, 192, "Толстый лазер на полэкрана.",
      harmful=True, hitbox=[hb_rect(512, 104)], tags=["beam", "flicker", "stretch-x"])(
    lambda: beam_active(512, 192, 104, 26, 192))


@model("attacks", "laser_emitter", 96, 96, "Излучатель лазера: ставится в начало луча, крутится перед выстрелом.",
       harmful=True, hitbox=[hb_circle(24)], tags=["spin"])
def _emitter():
    out = glow("glow", 48, 48, 48, H, alpha=0.4)
    out.append(circle(48, 48, 38, fill="none", stroke=H, stroke_width=4))
    for i in range(6):
        out.append(rect(45, 4, 6, 12, rx=2, fill=HOT, transform=f"rotate({i * 60} 48 48)"))
    out += [circle(48, 48, 22, fill=H, stroke=HOT, stroke_width=2), circle(48, 48, 10, fill=W)]
    return out


@model("attacks", "cross_laser_telegraph", 512, 512, "Предупреждение о лазерном кресте.",
       tags=["telegraph", "blink"])
def _cross_tel():
    return [beam_telegraph(512, 512, 48), group(beam_telegraph(512, 512, 48), transform="rotate(90 256 256)")]


@model("attacks", "cross_laser_active", 512, 512, "Лазерный крест со вспышкой в центре. Часто вращается.",
       harmful=True, hitbox=[hb_rect(512, 28), hb_rect(28, 512)], tags=["beam", "spin"])
def _cross_act():
    out = [beam_active(512, 512, 28, 8, 72),
           group(beam_active(512, 512, 28, 8, 72, with_def=False), transform="rotate(90 256 256)")]
    out += glow("flare", 256, 256, 80, HOT, alpha=0.8, inner=0.2)
    out += [poly(star(256, 256, 60, 10, 4, rot=-45), fill=W, fill_opacity=0.9), circle(256, 256, 18, fill=W)]
    return out


def pillar_body():
    return [rect(0, 4, 512, 12, fill=H, fill_opacity=0.25), rect(0, 112, 512, 12, fill=H, fill_opacity=0.25),
            rect(0, 16, 512, 96, fill=H), stripes(0, 512, 16, 112, period=40, width=16, opacity=0.22, color=HOT),
            line(0, 16, 512, 16, stroke=W, stroke_width=3, stroke_opacity=0.85),
            line(0, 112, 512, 112, stroke=W, stroke_width=3, stroke_opacity=0.85)]


model("attacks", "pillar_telegraph", 128, 512, "Предупреждение о падающей колонне.",
      tags=["telegraph", "blink", "stretch-y"])(
    lambda: [group(beam_telegraph(512, 128, 96), transform="translate(128 0) rotate(90)")])
model("attacks", "pillar_active", 128, 512, "Сплошная колонна-стена. Тянется по высоте.",
      harmful=True, hitbox=[hb_rect(96, 512)], tags=["stretch-y"])(
    lambda: [group(pillar_body(), transform="translate(128 0) rotate(90)")])


@model("attacks", "wall_block", 128, 128, "Блок-стена: из таких собирают коридоры и лабиринты.",
       harmful=True, hitbox=[hb_rect(112, 112)], tags=["block"])
def _wall_block():
    out = [rect(8, 8, 112, 112, rx=10, fill=H, stroke=HOT, stroke_width=3),
           rect(26, 26, 76, 76, rx=6, fill=HD, fill_opacity=0.55)]
    for x, y in [(22, 22), (106, 22), (22, 106), (106, 106)]:
        out.append(circle(x, y, 4, fill=HOT))
    return out


@model("attacks", "falling_block_telegraph", 128, 128, "Предупреждение: сюда упадёт блок.",
       tags=["telegraph", "blink"])
def _falling_tel():
    return [rect(10, 10, 108, 108, rx=8, fill=H, fill_opacity=0.1, stroke=H, stroke_width=3, stroke_opacity=0.85,
                 stroke_dasharray="14 10"),
            polyline([(44, 40), (64, 60), (84, 40)], stroke=H, stroke_width=8, stroke_linecap="round",
                     stroke_linejoin="round", stroke_opacity=0.85),
            polyline([(44, 66), (64, 86), (84, 66)], stroke=H, stroke_width=8, stroke_linecap="round",
                     stroke_linejoin="round", stroke_opacity=0.45)]


@model("attacks", "falling_block", 128, 128, "Падающий ящик с крестовиной.", harmful=True,
       hitbox=[hb_rect(108, 108)], tags=["block"])
def _falling_block():
    return [rect(10, 10, 108, 108, rx=8, fill=H, stroke=HOT, stroke_width=3),
            line(24, 24, 104, 104, stroke=HD, stroke_width=8, stroke_linecap="round"),
            line(104, 24, 24, 104, stroke=HD, stroke_width=8, stroke_linecap="round"),
            circle(64, 64, 10, fill=HOT)]


_SPIKE = [(32, 4), (60, 60), (4, 60)]


@model("attacks", "spike_single", 64, 64, "Одиночный шип остриём вверх.", harmful=True,
       hitbox=[hb_poly(_SPIKE)], tags=["spike"])
def _spike():
    return [poly(_SPIKE, fill=H, stroke=HOT, stroke_width=2, stroke_linejoin="round"),
            poly([(32, 22), (46, 52), (18, 52)], fill=HOT, fill_opacity=0.45)]


@model("attacks", "spike_row", 512, 64, "Ряд шипов на основании: пол или потолок арены.", harmful=True,
       hitbox=[hb_rect(512, 58, 256, 35)], tags=["spike", "stretch-x"])
def _spike_row():
    out = [rect(0, 54, 512, 10, fill=HD)]
    for i in range(8):
        x = i * 64
        out.append(poly([(x + 2, 56), (x + 32, 6), (x + 62, 56)], fill=H, stroke=HOT, stroke_width=2,
                        stroke_linejoin="round"))
        out.append(poly([(x + 18, 52), (x + 32, 26), (x + 46, 52)], fill=HOT, fill_opacity=0.4))
    return out


@model("attacks", "spike_ball", 128, 128, "Шипастый шар.", harmful=True, hitbox=[hb_circle(44)],
       tags=["spin"])
def _spike_ball():
    out = glow("glow", 64, 64, 64, H, alpha=0.35)
    for i in range(12):
        a = i * 30
        out.append(poly([polar(64, 64, 34, a - 13), polar(64, 64, 62, a), polar(64, 64, 34, a + 13)], fill=H,
                        stroke=HOT, stroke_width=1.5, stroke_linejoin="round"))
    out += [radial("body", (0, HOT, 1), (0.6, H, 1), (1, HD, 1), fx=0.38, fy=0.35),
            circle(64, 64, 38, fill="url(#body)"),
            circle(64, 64, 24, fill="none", stroke=HOT, stroke_width=3), circle(64, 64, 8, fill=W)]
    return out


@model("attacks", "saw_blade", 128, 128, "Циркулярная пила. Быстро вращается.", harmful=True,
       hitbox=[hb_circle(56)], tags=["spin"])
def _saw():
    teeth = []
    N = 18
    for i in range(N):
        a0 = i * 360 / N
        teeth += [polar(64, 64, 46, a0), polar(64, 64, 62, a0 + 360 / N * 0.6)]
    out = glow("glow", 64, 64, 64, H, alpha=0.3)
    out += [poly(teeth, fill=H, stroke=HOT, stroke_width=2, stroke_linejoin="round"),
            circle(64, 64, 44, fill=HD, fill_opacity=0.45),
            circle(64, 64, 30, fill="none", stroke=HOT, stroke_width=3)]
    for i in range(6):
        x, y = polar(64, 64, 18, i * 60)
        out.append(circle(x, y, 4.5, fill=HD))
    out.append(circle(64, 64, 8, fill=W))
    return out


@model("attacks", "shockwave_ring", 256, 256, "Ударная волна: кольцо расширяется от центра.", harmful=True,
       hitbox=[hb_ring(108, 12)], tags=["expand"])
def _shockwave():
    return [circle(128, 128, 108, fill="none", stroke=H, stroke_opacity=0.25, stroke_width=30),
            circle(128, 128, 108, fill="none", stroke=H, stroke_width=12),
            circle(128, 128, 108, fill="none", stroke=W, stroke_width=3, stroke_opacity=0.9)]


@model("attacks", "shockwave_thin", 256, 256, "Тонкая ударная волна.", harmful=True,
       hitbox=[hb_ring(118, 5)], tags=["expand"])
def _shockwave_thin():
    return [circle(128, 128, 118, fill="none", stroke=H, stroke_opacity=0.25, stroke_width=16),
            circle(128, 128, 118, fill="none", stroke=H, stroke_width=5),
            circle(128, 128, 118, fill="none", stroke=W, stroke_width=1.5, stroke_opacity=0.9)]


@model("attacks", "ring_gap", 256, 256, "Кольцо с проходом: игрок должен проскочить в щель. Вращается.",
       harmful=True, hitbox=[hb_ring(108, 16, arc=(30, 330))], tags=["spin", "expand"])
def _ring_gap():
    return [path(arc_band(128, 128, 126, 90, 30, 330), fill=H, fill_opacity=0.18),
            path(arc_band(128, 128, 116, 100, 30, 330), fill=H, stroke=HOT, stroke_width=2,
                 stroke_linejoin="round"),
            path(arc_path(128, 128, 108, 30, 330), fill="none", stroke=W, stroke_width=2.5, stroke_opacity=0.85)]


@model("attacks", "pulse_telegraph", 256, 256, "Предупреждение о круговом взрыве.",
       tags=["telegraph", "blink"])
def _pulse_tel():
    return [circle(128, 128, 112, fill=H, fill_opacity=0.1, stroke=H, stroke_width=3, stroke_opacity=0.85,
                   stroke_dasharray="14 10"),
            line(112, 128, 144, 128, stroke=H, stroke_width=3, stroke_opacity=0.7),
            line(128, 112, 128, 144, stroke=H, stroke_width=3, stroke_opacity=0.7)]


@model("attacks", "pulse_active", 256, 256, "Круговой взрыв: заливка на месте предупреждения.", harmful=True,
       hitbox=[hb_circle(112)], tags=["pulse"])
def _pulse_act():
    return [radial("outer", (0, H, 0.4), (0.87, H, 0.4), (1, H, 0)), circle(128, 128, 128, fill="url(#outer)"),
            radial("fill", (0, HOT, 0.95), (0.7, H, 1), (1, H, 1)), circle(128, 128, 112, fill="url(#fill)"),
            circle(128, 128, 112, fill="none", stroke=W, stroke_width=3, stroke_opacity=0.9)]


def bomb_core(cx, cy):
    out = [circle(cx, cy, 30, fill=H, stroke=HOT, stroke_width=2),
           circle(cx, cy, 20, fill="none", stroke=HOT, stroke_width=3)]
    for a in (45, 135, 225, 315):
        out.append(rect(cx - 3, cy - 35, 6, 10, rx=2, fill=HOT, transform=f"rotate({a} {n(cx)} {n(cy)})"))
    out.append(circle(cx, cy, 8, fill=W))
    return out


@model("attacks", "bomb_core", 96, 96, "Бомба: пульсирует несколько тактов и взрывается пулями.",
       harmful=True, hitbox=[hb_circle(30)], tags=["pulse"])
def _bomb():
    return [glow("glow", 48, 48, 48, H, alpha=0.4), bomb_core(48, 48)]


@model("attacks", "bomb_armed", 128, 128, "Взведённая бомба с пунктирным радиусом взрыва.",
       harmful=True, hitbox=[hb_circle(30)], tags=["blink"])
def _bomb_armed():
    out = [circle(64, 64, 58, fill=H, fill_opacity=0.08, stroke=H, stroke_width=2.5, stroke_opacity=0.8,
                  stroke_dasharray="10 8")]
    for a in (0, 90, 180, 270):
        out.append(rect(62, 2, 4, 10, rx=2, fill=H, transform=f"rotate({a} 64 64)"))
    out += [glow("glow", 64, 64, 48, H, alpha=0.4), bomb_core(64, 64)]
    return out


@model("attacks", "explosion_burst", 256, 256, "Вспышка взрыва (1–2 кадра после бомбы).", harmful=True,
       hitbox=[hb_circle(96)], tags=["expand"])
def _explosion():
    return [radial("boom", (0, W, 1), (0.3, HOT, 1), (0.75, H, 1), (1, H, 0.85)),
            poly(star(128, 128, 122, 70, 16), fill="url(#boom)"),
            poly(star(128, 128, 70, 40, 16, rot=-90 + 11.25), fill=W, fill_opacity=0.7)]


_SHRAPNEL = [polar(128, 128, 100, i * 30) for i in range(12)]


@model("attacks", "shrapnel_ring", 256, 256, "Кольцо осколков, разлетающихся от центра.", harmful=True,
       hitbox=[hb_circle(12, x, y) for x, y in _SHRAPNEL], tags=["expand", "pattern"])
def _shrapnel():
    out = [circle(128, 128, 40, fill="none", stroke=HOT, stroke_width=3, stroke_opacity=0.8),
            poly(star(128, 128, 22, 6, 4, rot=-45), fill=W, fill_opacity=0.85)]
    for i in range(12):
        a = i * 30
        out.append(poly([polar(128, 128, 84, a - 7), polar(128, 128, 118, a), polar(128, 128, 84, a + 7)], fill=H,
                        stroke=HOT, stroke_width=1.5, stroke_linejoin="round"))
    return out


@model("attacks", "rotating_bar", 512, 64, "Вращающаяся балка с осью в центре.", harmful=True,
       hitbox=[hb_rect(496, 28)], tags=["spin", "stretch-x"])
def _bar():
    return [rect(0, 6, 512, 52, rx=26, fill=H, fill_opacity=0.22),
            rect(8, 18, 496, 28, rx=14, fill=H, stroke=HOT, stroke_width=2),
            rect(24, 29, 464, 6, rx=3, fill=W, fill_opacity=0.9),
            circle(256, 32, 20, fill=HD, stroke=HOT, stroke_width=3), circle(256, 32, 7, fill=W)]


@model("attacks", "spinner_cross", 256, 256, "Крестовина из двух балок: вращается в центре арены.",
       harmful=True, hitbox=[hb_rect(240, 32), hb_rect(32, 240)], tags=["spin"])
def _spinner_cross():
    out = glow("glow", 128, 128, 128, H, alpha=0.22, inner=0.2)
    out += [rect(8, 112, 240, 32, rx=16, fill=H, stroke=HOT, stroke_width=2),
            rect(112, 8, 32, 240, rx=16, fill=H, stroke=HOT, stroke_width=2),
            rect(20, 125, 216, 6, rx=3, fill=W, fill_opacity=0.85),
            rect(125, 20, 6, 216, rx=3, fill=W, fill_opacity=0.85),
            circle(128, 128, 28, fill=HD, stroke=HOT, stroke_width=4), circle(128, 128, 9, fill=W)]
    return out


_TRI_HB = [hb_rect(118, 30, 128 + 59 * math.cos(math.radians(a)), 128 + 59 * math.sin(math.radians(a)), angle=a)
           for a in (0, 120, 240)]


@model("attacks", "spinner_tri", 256, 256, "Трёхлопастная вертушка.", harmful=True, hitbox=_TRI_HB,
       tags=["spin"])
def _spinner_tri():
    out = glow("glow", 128, 128, 128, H, alpha=0.22, inner=0.2)
    for a in (0, 120, 240):
        out.append(rect(128, 113, 118, 30, rx=15, fill=H, stroke=HOT, stroke_width=2,
                        transform=f"rotate({a} 128 128)"))
        out.append(rect(140, 125, 96, 6, rx=3, fill=W, fill_opacity=0.85, transform=f"rotate({a} 128 128)"))
    out += [circle(128, 128, 28, fill=HD, stroke=HOT, stroke_width=4), circle(128, 128, 9, fill=W)]
    return out


@model("attacks", "homing_missile", 96, 48, "Самонаводящаяся ракета с огненным хвостом.", harmful=True,
       hitbox=[hb_rect(66, 24, 57, 24)], tags=["directional"])
def _missile():
    return [linear("flame", 0, 0, 1, 0, (0, HOT, 0), (1, HOT, 0.95)),
            poly([(24, 16), (2, 24), (24, 32)], fill="url(#flame)"),
            poly([(26, 13), (12, 2), (38, 13)], fill=HD, stroke=HOT, stroke_width=1.5, stroke_linejoin="round"),
            poly([(26, 35), (12, 46), (38, 35)], fill=HD, stroke=HOT, stroke_width=1.5, stroke_linejoin="round"),
            path("M90,24 Q78,10 60,12 L24,12 L24,36 L60,36 Q78,38 90,24 Z", fill=H, stroke=HOT, stroke_width=2,
                 stroke_linejoin="round"),
            circle(62, 24, 5, fill=W)]


_WAVE = [(x, 64 + 34 * math.sin(2 * math.pi * x / 256)) for x in range(0, 513, 8)]


@model("attacks", "wave_band", 512, 128, "Синусоидальная волна-лента. Ползёт по экрану.", harmful=True,
       hitbox=[hb_polyline(_WAVE[::4], 18)], tags=["beam", "stretch-x"])
def _wave():
    common = dict(stroke_linecap="round", stroke_linejoin="round")
    return [polyline(_WAVE, stroke=H, stroke_opacity=0.22, stroke_width=44, **common),
            polyline(_WAVE, stroke=H, stroke_width=18, **common),
            polyline(_WAVE, stroke=HOT, stroke_width=8, stroke_opacity=0.6, **common),
            polyline(_WAVE, stroke=W, stroke_width=3, stroke_opacity=0.9, **common)]


_ZIG = [(i * 32, 20 if i % 2 == 0 else 76) for i in range(17)]


@model("attacks", "zigzag_beam", 512, 96, "Зигзагообразный разряд-молния.", harmful=True,
       hitbox=[hb_polyline(_ZIG, 14)], tags=["beam", "flicker", "stretch-x"])
def _zigzag():
    return [polyline(_ZIG, stroke=H, stroke_opacity=0.22, stroke_width=30, stroke_linejoin="round"),
            polyline(_ZIG, stroke=H, stroke_width=14, stroke_linejoin="miter"),
            polyline(_ZIG, stroke=W, stroke_width=3, stroke_opacity=0.9, stroke_linejoin="miter")]


_SPIRAL = []
for _arm in range(3):
    for _j in range(10):
        _t = _j / 9
        _x, _y = polar(128, 128, 16 + _t * 100, _arm * 120 + _t * 200)
        _SPIRAL.append((_x, _y, 3 + _t * 6))


@model("attacks", "spiral_arms", 256, 256, "Трёхрукавная спираль из пуль (вращающийся узор).", harmful=True,
       hitbox=[hb_circle(round(r, 1), x, y) for x, y, r in _SPIRAL], tags=["spin", "pattern"])
def _spiral():
    return [ORB_GLOW] + [orb_at(x, y, r) for x, y, r in _SPIRAL]


_RING_ORBS = [polar(128, 128, 100, i * 22.5) for i in range(16)]


@model("attacks", "bullet_ring", 256, 256, "Кольцо из 16 пуль — классический залп во все стороны.", harmful=True,
       hitbox=[hb_circle(8, x, y) for x, y in _RING_ORBS], tags=["expand", "pattern"])
def _bullet_ring():
    return [ORB_GLOW] + [orb_at(x, y, 9) for x, y in _RING_ORBS]


_FAN = ([(polar(24, 128, 110, a), a) for a in range(-36, 37, 18)]
        + [(polar(24, 128, 190, a), a) for a in range(-36, 37, 12)])


@model("attacks", "bullet_fan", 256, 256, "Веер пуль из точки слева (точка привязки — источник залпа).",
       harmful=True, hitbox=[hb_circle(8, p[0], p[1]) for p, _ in _FAN], tags=["pattern"],
       anchor=(24 / 256, 0.5))
def _bullet_fan():
    out = glow("glow", 24, 128, 28, HOT, alpha=0.5)
    out.append(circle(24, 128, 10, fill=HOT, fill_opacity=0.8))
    for (x, y), a in _FAN:
        out.append(poly(regular(x, y, 12, 3, rot=a), **PELLET))
    return out


@model("attacks", "cone_telegraph", 512, 512, "Предупреждение о конусном ударе 60°. Привязка — вершина слева.",
       tags=["telegraph", "blink"], anchor=(0, 0.5))
def _cone_tel():
    return [path(wedge(0, 256, 500, -30, 30), fill=H, fill_opacity=0.1, stroke=H, stroke_width=3,
                 stroke_opacity=0.85, stroke_dasharray="18 12", stroke_linejoin="round")]


@model("attacks", "cone_active", 512, 512, "Конусный удар-выдох на 60°. Привязка — вершина слева.", harmful=True,
       hitbox=[hb_sector(500, -30, 30, 0, 256)], tags=["beam", "flicker"], anchor=(0, 0.5))
def _cone_act():
    return [linear("cone", 0, 0, 1, 0, (0, W, 0.95), (0.15, HOT, 0.9), (0.6, H, 0.85), (1, H, 0.5)),
            path(wedge(0, 256, 500, -30, 30), fill="url(#cone)"),
            line(0, 256, *polar(0, 256, 500, -30), stroke=W, stroke_width=3, stroke_opacity=0.8),
            line(0, 256, *polar(0, 256, 500, 30), stroke=W, stroke_width=3, stroke_opacity=0.8)]


@model("attacks", "grid_cell_telegraph", 64, 64, "Клетка пола перед ударом (атаки по сетке).",
       tags=["telegraph", "blink"])
def _grid_tel():
    return [rect(3, 3, 58, 58, rx=4, fill=H, fill_opacity=0.12, stroke=H, stroke_width=2.5, stroke_opacity=0.85,
                 stroke_dasharray="8 6")]


@model("attacks", "grid_cell_active", 64, 64, "Клетка пола, которая бьёт.", harmful=True,
       hitbox=[hb_rect(60, 60)], tags=["pulse"])
def _grid_act():
    return [rect(2, 2, 60, 60, rx=4, fill=H, stroke=HOT, stroke_width=2),
            rect(14, 14, 36, 36, rx=3, fill=HOT, fill_opacity=0.5), rect(26, 26, 12, 12, rx=2, fill=W)]


@model("attacks", "beat_square", 128, 128, "Квадрат, который пульсирует строго в такт.", harmful=True,
       hitbox=[hb_rect(114, 114)], tags=["pulse"])
def _beat_square():
    out = glow("glow", 64, 64, 64, H, alpha=0.3, inner=0.5)
    out += [rect(10, 10, 108, 108, rx=10, fill="none", stroke=H, stroke_width=6),
            rect(30, 30, 68, 68, rx=6, fill=H), rect(46, 46, 36, 36, rx=4, fill=HOT), rect(58, 58, 12, 12, fill=W)]
    return out


@model("attacks", "crusher", 256, 128, "Пресс с зубьями: опускается сверху и давит.", harmful=True,
       hitbox=[hb_rect(248, 120, 128, 64)], tags=["block"])
def _crusher():
    out = [rect(4, 4, 248, 84, rx=6, fill=H, stroke=HOT, stroke_width=2.5),
           stripes(12, 244, 16, 76, period=36, width=12, opacity=0.2, color=HOT)]
    for i in range(8):
        x = i * 32
        out.append(poly([(x + 2, 86), (x + 16, 124), (x + 30, 86)], fill=H, stroke=HOT, stroke_width=1.5,
                        stroke_linejoin="round"))
    return out


@model("attacks", "shuriken", 96, 96, "Сюрикен-вертушка.", harmful=True, hitbox=[hb_circle(30)], tags=["spin"])
def _shuriken():
    blade = []
    for a in (0, 90, 180, 270):
        blade += [polar(48, 48, 46, a - 90), polar(48, 48, 30, a - 90 + 22), polar(48, 48, 16, a - 90 + 60)]
    out = glow("glow", 48, 48, 48, H, alpha=0.3)
    out += [poly(blade, fill=H, stroke=HOT, stroke_width=2, stroke_linejoin="round"),
            circle(48, 48, 10, fill=HD, stroke=HOT, stroke_width=2), circle(48, 48, 4, fill=W)]
    return out


_ORBIT = [polar(128, 128, 96, i * 45) for i in range(8)]


@model("attacks", "orbit_shards", 256, 256, "Восемь осколков по орбите: вращаются вокруг босса или игрока.",
       harmful=True, hitbox=[hb_circle(10, x, y) for x, y in _ORBIT], tags=["spin", "pattern"])
def _orbit():
    out = [circle(128, 128, 96, fill="none", stroke=H, stroke_opacity=0.25, stroke_width=1.5,
                  stroke_dasharray="4 8")]
    kite = [(14, 0), (-8, -7), (-3, 0), (-8, 7)]
    for i, (x, y) in enumerate(_ORBIT):
        a = math.radians(i * 45 + 90)
        p = [(x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a)) for px, py in kite]
        out.append(poly(p, fill=H, stroke=HOT, stroke_width=1.5, stroke_linejoin="round"))
    return out


@model("attacks", "warning_sign", 128, 128, "Знак «!» перед опасной атакой.", tags=["telegraph", "blink"])
def _warning_sign():
    return [poly([(64, 12), (120, 110), (8, 110)], fill=H, fill_opacity=0.15, stroke=H, stroke_width=8,
                 stroke_linejoin="round"),
            rect(58, 42, 12, 40, rx=6, fill=H), circle(64, 96, 7, fill=H)]


@model("attacks", "warning_arrow", 128, 128, "Стрелка с краю экрана: оттуда прилетит атака.",
       tags=["telegraph", "blink", "directional"])
def _warning_arrow():
    common = dict(stroke=H, stroke_width=14, stroke_linecap="round", stroke_linejoin="round")
    return [polyline([(30, 24), (70, 64), (30, 104)], stroke_opacity=0.45, **common),
            polyline([(62, 24), (102, 64), (62, 104)], **common)]


@model("attacks", "snake_head", 64, 64, "Голова змейки: за ней тянется цепочка сегментов.", harmful=True,
       hitbox=[hb_circle(24)], tags=["directional"])
def _snake_head():
    return [glow("glow", 32, 32, 32, H, alpha=0.3),
            poly([(60, 32), (40, 8), (8, 12), (8, 52), (40, 56)], fill=H, stroke=HOT, stroke_width=2.5,
                 stroke_linejoin="round"),
            circle(38, 22, 4, fill=W), circle(38, 42, 4, fill=W)]


@model("attacks", "snake_segment", 48, 48, "Сегмент тела змейки.", harmful=True, hitbox=[hb_circle(18)],
       tags=["chain"])
def _snake_seg():
    return [circle(24, 24, 18, fill=H, stroke=HOT, stroke_width=3), circle(24, 24, 9, fill=HD),
            circle(24, 24, 4, fill=HOT)]


@model("attacks", "snake_tail", 48, 48, "Хвост змейки (смотрит назад, влево).", harmful=True,
       hitbox=[hb_circle(12)], tags=["chain"])
def _snake_tail():
    return [poly([(40, 10), (40, 38), (4, 24)], fill=H, stroke=HOT, stroke_width=2.5, stroke_linejoin="round")]


# ===========================================================================
# БОССЫ
# ===========================================================================


@model("bosses", "boss_core_hex", 256, 256, "Ядро босса из вложенных шестиугольников.", harmful=True,
       hitbox=[hb_circle(96)], tags=["pulse", "spin"])
def _boss_hex():
    out = glow("glow", 128, 128, 128, H, alpha=0.35, inner=0.6)
    out += [poly(regular(128, 128, 110, 6), fill=HD, stroke=H, stroke_width=6, stroke_linejoin="round"),
            poly(regular(128, 128, 80, 6), fill=H, stroke=HOT, stroke_width=3, stroke_linejoin="round"),
            poly(regular(128, 128, 50, 6, rot=0), fill=HOT, fill_opacity=0.9),
            circle(128, 128, 22, fill=W)]
    return out


@model("bosses", "boss_core_rings", 256, 256,
       "Ядро в кольцах с разрывами. Кольца можно вращать в разные стороны.", harmful=True,
       hitbox=[hb_circle(52), hb_ring(110, 16)], tags=["spin"])
def _boss_rings():
    out = glow("glow", 128, 128, 128, H, alpha=0.3, inner=0.5)
    for i in range(4):
        out.append(path(arc_band(128, 128, 118, 102, i * 90 + 10, i * 90 + 80), fill=H, stroke=HOT,
                        stroke_width=1.5))
    for i in range(3):
        out.append(path(arc_band(128, 128, 90, 76, i * 120 + 40, i * 120 + 140), fill=HD, stroke=H,
                        stroke_width=1.5))
    out += [radial("core", (0, W, 1), (0.4, HOT, 1), (1, H, 1)), circle(128, 128, 52, fill="url(#core)"),
            circle(128, 128, 36, fill="none", stroke=HD, stroke_width=3), circle(128, 128, 14, fill=W)]
    return out


@model("bosses", "boss_shell_arc", 256, 256,
       "Сегмент брони (90°). Четыре копии с поворотом образуют оболочку вокруг ядра.", harmful=True,
       hitbox=[hb_ring(106, 32, arc=(-45, 45))], tags=["spin"])
def _boss_shell():
    out = [path(arc_band(128, 128, 122, 90, -45, 45), fill=H, stroke=HOT, stroke_width=2.5,
                stroke_linejoin="round"),
           path(arc_path(128, 128, 106, -38, 38), fill="none", stroke=HD, stroke_width=3,
                stroke_dasharray="10 8")]
    for a in (-30, 0, 30):
        x, y = polar(128, 128, 106, a)
        out.append(circle(x, y, 4, fill=HOT))
    return out


@model("bosses", "boss_crown", 256, 128, "Корона из шипов — сверху на ядре босса.", harmful=True,
       hitbox=[hb_rect(224, 108, 128, 58)], tags=["spike"])
def _boss_crown():
    out = []
    for x, tip in zip((40, 84, 128, 172, 216), (30, 16, 4, 16, 30)):
        out.append(poly([(x - 20, 88), (x, tip), (x + 20, 88)], fill=H, stroke=HOT, stroke_width=2,
                        stroke_linejoin="round"))
    out.append(poly([(16, 112), (240, 112), (228, 84), (28, 84)], fill=HD, stroke=HOT, stroke_width=2.5,
                    stroke_linejoin="round"))
    for i, x in enumerate((60, 96, 128, 160, 196)):
        out.append(circle(x, 98, 6, fill=W if i == 2 else HOT))
    return out


_ARM = [(24, 10), (300, 22), (380, 32), (300, 42), (24, 54)]


@model("bosses", "boss_arm", 384, 64, "Рука-клинок босса. Точка привязки — сустав слева, вокруг него махать.",
       harmful=True, hitbox=[hb_poly(_ARM)], tags=["spin"], anchor=(24 / 384, 0.5))
def _boss_arm():
    return [poly(_ARM, fill=H, stroke=HOT, stroke_width=2, stroke_linejoin="round"),
            line(48, 32, 340, 32, stroke=W, stroke_width=2.5, stroke_opacity=0.7),
            circle(150, 32, 10, fill=HD, stroke=HOT, stroke_width=2),
            circle(260, 32, 8, fill=HD, stroke=HOT, stroke_width=2),
            circle(24, 32, 24, fill=HD, stroke=HOT, stroke_width=3), circle(24, 32, 8, fill=W)]


_LUNAR = phase_outline(128, 128, 100, -0.45)
_LUNAR_ORBS = [polar(128, 128, 116, a) for a in (-60, -30, 0, 30, 60)]


@model("bosses", "boss_lunar", 256, 256, "Лунный босс: огромный огненный серп со свитой из пуль.",
       harmful=True, hitbox=[hb_poly(_LUNAR)] + [hb_circle(7, x, y) for x, y in _LUNAR_ORBS],
       tags=["pulse"])
def _boss_lunar():
    out = shape_glow(phase_path(128, 128, 100, -0.45), width=32)
    out += [radial("surface", (0, HOT, 1), (0.6, H, 1), (1, HD, 1), units="userSpaceOnUse", cx=128, cy=128, r=100,
                   fx=64, fy=96),
            path(phase_path(128, 128, 100, -0.45), fill="url(#surface)", stroke=HOT, stroke_width=3,
                 stroke_linejoin="round"),
            path(arc_path(128, 128, 88, 125, 235), fill="none", stroke=W, stroke_opacity=0.45, stroke_width=1.5,
                 stroke_linecap="round"),
            circle(56, 128, 15, fill=HD, stroke=HOT, stroke_width=3), circle(56, 128, 6, fill=W), ORB_GLOW]
    for x, y in _LUNAR_ORBS:
        out.append(orb_at(x, y, 7))
    return out


@model("bosses", "boss_minion_diamond", 64, 64, "Приспешник-ромб.", harmful=True, hitbox=[hb_circle(22)],
       tags=["spin"])
def _minion_diamond():
    return [glow("glow", 32, 32, 32, H, alpha=0.3),
            poly(regular(32, 32, 28, 4), fill=H, stroke=HOT, stroke_width=2.5, stroke_linejoin="round"),
            poly(regular(32, 32, 14, 4), fill=HD), circle(32, 32, 5, fill=W)]


@model("bosses", "boss_minion_tri", 64, 64, "Приспешник-треугольник, летит остриём вперёд.", harmful=True,
       hitbox=[hb_circle(20)], tags=["directional"])
def _minion_tri():
    return [glow("glow", 32, 32, 32, H, alpha=0.3),
            poly([(60, 32), (10, 8), (20, 32), (10, 56)], fill=H, stroke=HOT, stroke_width=2.5,
                 stroke_linejoin="round"),
            circle(34, 32, 5, fill=W)]


@model("bosses", "boss_minion_square", 64, 64, "Приспешник-квадрат с крестом.", harmful=True,
       hitbox=[hb_rect(44, 44)], tags=["spin"])
def _minion_square():
    return [glow("glow", 32, 32, 32, H, alpha=0.3),
            rect(10, 10, 44, 44, rx=6, fill=H, stroke=HOT, stroke_width=2.5),
            line(20, 20, 44, 44, stroke=HD, stroke_width=5, stroke_linecap="round"),
            line(44, 20, 20, 44, stroke=HD, stroke_width=5, stroke_linecap="round"),
            circle(32, 32, 4, fill=W)]


# ===========================================================================
# ИГРОК
# ===========================================================================


def player_shape(shape, cx, cy, s, **kw):
    if shape == "square":
        return rect(cx - s, cy - s, 2 * s, 2 * s, rx=s * 0.28, **kw)
    if shape == "circle":
        return circle(cx, cy, s * 1.08, **kw)
    if shape == "triangle":
        return poly(regular(cx, cy, s * 1.3, 3, rot=0), **kw)
    if shape == "diamond":
        return poly(regular(cx, cy, s * 1.3, 4), **kw)
    if shape == "hex":
        return poly(regular(cx, cy, s * 1.15, 6, rot=0), **kw)
    raise ValueError(shape)


def player_model(shape, color, size=48, s=12):
    c = size / 2
    out = glow("glow", c, c, c, color, alpha=0.4)
    out.append(player_shape(shape, c, c, s, fill=color, stroke=W, stroke_opacity=0.4, stroke_width=1.5,
                            stroke_linejoin="round"))
    out.append(player_shape(shape, c, c, s * 0.42, fill=W, fill_opacity=0.9))
    return out


PLAYER_NAMES = {"square": "квадрат", "circle": "круг", "triangle": "треугольник", "diamond": "ромб",
                "hex": "шестиугольник"}
for _shape, _ru in PLAYER_NAMES.items():
    model("player", f"player_{_shape}", 48, 48, f"Игрок-{_ru}.", hitbox=[hb_circle(10)],
          tags=["player"] + (["directional"] if _shape == "triangle" else []))(
        lambda s=_shape: player_model(s, PL))

for _color, _ru in [("violet", "фиолетовый"), ("yellow", "жёлтый"), ("blue", "синий")]:
    model("player", f"player_diamond_{_color}", 48, 48, f"Игрок-ромб, {_ru} — для кооператива.",
          hitbox=[hb_circle(10)], tags=["player"])(lambda c=_color: player_model("diamond", PALETTE[f"player_{c}"]))


@model("player", "player_hurt", 48, 48, "Кадр получения урона: белая вспышка.", tags=["player", "blink"])
def _player_hurt():
    return [glow("glow", 24, 24, 24, W, alpha=0.6),
            player_shape("diamond", 24, 24, 12, fill=W, stroke=PL, stroke_width=2.5, stroke_linejoin="round")]


@model("player", "player_shield", 64, 64, "Игрок под щитом.", hitbox=[hb_circle(10)], tags=["player", "pulse"])
def _player_shield():
    out = [circle(32, 32, 27, fill=PL, fill_opacity=0.12),
           circle(32, 32, 27, fill="none", stroke=PL, stroke_width=3, stroke_opacity=0.85),
           circle(32, 32, 27, fill="none", stroke=W, stroke_width=1, stroke_opacity=0.6)]
    out.append(player_shape("diamond", 32, 32, 10, fill=PL, stroke=W, stroke_opacity=0.4, stroke_width=1.5))
    out.append(player_shape("diamond", 32, 32, 4.2, fill=W, fill_opacity=0.9))
    return out


@model("player", "player_ghost", 48, 48, "Призрак: неуязвимость после урона или возрождение.",
       tags=["player", "blink"])
def _player_ghost():
    return [player_shape("diamond", 24, 24, 12, fill=PL, fill_opacity=0.12, stroke=PL, stroke_width=2,
                         stroke_opacity=0.8, stroke_dasharray="4 3", stroke_linejoin="round")]


@model("player", "player_dash_trail", 128, 48, "След рывка. Привязка — правый край, ставится позади игрока.",
       tags=["player", "fx"], anchor=(1, 0.5))
def _dash_trail():
    return [linear("trail", 0, 0, 1, 0, (0, PL, 0), (1, PL, 0.75)),
            poly([(0, 24), (112, 10), (128, 24), (112, 38)], fill="url(#trail)"),
            linear("core", 0, 0, 1, 0, (0, W, 0), (1, W, 0.8)),
            poly([(40, 24), (116, 19), (124, 24), (116, 29)], fill="url(#core)")]


for _i in range(1, 5):
    model("player", f"player_fragment_{_i}", 16, 16, "Осколок игрока при «смерти» (разлетаются в стороны).",
          tags=["player", "fx", "spin"])(lambda s=_i: [poly(blob(8, 8, 7, 3, s * 11, jitter=0.35), fill=PL)])


# ===========================================================================
# ЭФФЕКТЫ
# ===========================================================================

for _name, _color, _ru in [("white", W, "белое"), ("hazard", H, "огненное"), ("player", PL, "мятное")]:
    model("fx", f"glow_soft_{_name}", 128, 128, f"Мягкое {_ru} свечение. Подкладывается под объекты.",
          tags=["fx", "pulse"])(lambda c=_color: [radial("g", (0, c, 0.8), (0.4, c, 0.35), (1, c, 0)),
                                                  circle(64, 64, 64, fill="url(#g)")])


@model("fx", "beam_flare", 128, 128, "Блик в начале или конце луча.", tags=["fx", "flicker"])
def _beam_flare():
    out = glow("glow", 64, 64, 64, HOT, alpha=0.6, inner=0.15)
    out += [poly(star(64, 64, 60, 8, 4), fill=W), poly(star(64, 64, 34, 6, 4, rot=-45), fill=W, fill_opacity=0.7),
            circle(64, 64, 12, fill=W)]
    return out


@model("fx", "flash_burst", 256, 256, "Белая вспышка на сильную долю (экранный акцент).", tags=["fx", "expand"])
def _flash():
    out = glow("glow", 128, 128, 128, W, alpha=0.55, inner=0.1)
    out.append(poly(star(128, 128, 124, 30, 24), fill=W, fill_opacity=0.65))
    return out


@model("fx", "beat_ring", 256, 256, "Тонкое кольцо, расходится на каждый удар музыки.", tags=["fx", "expand"])
def _beat_ring():
    return [circle(128, 128, 120, fill="none", stroke=W, stroke_width=3, stroke_opacity=0.7)]


@model("fx", "hit_spark", 128, 128, "Искры от попадания или столкновения.", tags=["fx", "expand"])
def _hit_spark():
    out = []
    for i in range(8):
        a = i * 45 + 22.5
        r = 58 if i % 2 == 0 else 40
        out.append(poly([polar(64, 64, 14, a - 6), polar(64, 64, r, a), polar(64, 64, 14, a + 6)],
                        fill=W if i % 2 == 0 else HOT))
    out.append(circle(64, 64, 8, fill=W))
    return out


@model("fx", "speed_lines", 256, 128, "Линии скорости для рывков и быстрых участков.", tags=["fx", "flicker"])
def _speed_lines():
    out = [linear("fade", 0, 0, 1, 0, (0, W, 0), (0.5, W, 0.6), (1, W, 0))]
    for y, x0, x1 in [(16, 40, 230), (34, 10, 160), (52, 70, 250), (70, 0, 190), (88, 50, 220),
                      (106, 20, 140), (120, 90, 250)]:
        out.append(rect(x0, y - 1.5, x1 - x0, 3, rx=1.5, fill="url(#fade)"))
    return out


@model("fx", "hazard_stripes", 128, 128, "Бесшовная текстура полос для зон предупреждения.",
       tags=["fx", "telegraph", "tile"])
def _hazard_stripes():
    return stripes(0, 128, 0, 128, period=32, width=16, opacity=0.25)


@model("fx", "telegraph_corners", 128, 128, "Уголки-рамка для выделения зоны атаки. Растягиваются.",
       tags=["fx", "telegraph", "blink"])
def _corners():
    common = dict(stroke=H, stroke_width=6, stroke_linecap="round", stroke_linejoin="round")
    return [polyline([(6, 34), (6, 6), (34, 6)], **common), polyline([(94, 6), (122, 6), (122, 34)], **common),
            polyline([(122, 94), (122, 122), (94, 122)], **common), polyline([(34, 122), (6, 122), (6, 94)], **common)]


@model("fx", "smoke_puff", 64, 64, "Облачко дыма после взрыва или приземления.", tags=["fx", "expand"])
def _smoke():
    return [circle(26, 36, 16, fill=NEU_L, fill_opacity=0.6), circle(40, 30, 18, fill=NEU_L, fill_opacity=0.6),
            circle(34, 42, 14, fill=NEU_L, fill_opacity=0.5), circle(36, 26, 8, fill=MOON_SHADE, fill_opacity=0.35)]


model("fx", "dust_dot", 16, 16, "Пылинка для фона.", tags=["fx", "twinkle"])(
    lambda: [radial("g", (0, W, 0.9), (1, W, 0)), circle(8, 8, 8, fill="url(#g)")])
model("fx", "ember", 16, 16, "Тлеющая искра (летит от огненных атак).", tags=["fx", "twinkle"])(
    lambda: [radial("g", (0, HOT, 1), (0.5, H, 0.6), (1, H, 0)), circle(8, 8, 8, fill="url(#g)")])
model("fx", "trail_dot", 16, 16, "Точка следа за игроком.", tags=["fx", "player"])(
    lambda: [radial("g", (0, PL, 0.9), (1, PL, 0)), circle(8, 8, 8, fill="url(#g)")])


# ===========================================================================
# ИНТЕРФЕЙС
# ===========================================================================


@model("ui", "health_pip_full", 32, 32, "Ячейка здоровья: полная.", tags=["ui"])
def _pip_full():
    return [poly(regular(16, 16, 13, 4), fill=PL, stroke=W, stroke_opacity=0.5, stroke_width=1.5),
            poly(regular(16, 16, 5, 4), fill=W, fill_opacity=0.85)]


@model("ui", "health_pip_empty", 32, 32, "Ячейка здоровья: пустая.", tags=["ui"])
def _pip_empty():
    return [poly(regular(16, 16, 12, 4), fill=PL, fill_opacity=0.08, stroke=PL, stroke_opacity=0.6, stroke_width=2)]


@model("ui", "beat_marker", 32, 32, "Метка доли на шкале ритма.", tags=["ui", "pulse"])
def _beat_marker():
    return [glow("glow", 16, 16, 16, UI, alpha=0.4), circle(16, 16, 7, fill=UI)]


@model("ui", "beat_marker_strong", 32, 32, "Метка сильной доли.", tags=["ui", "pulse"])
def _beat_marker_strong():
    return [glow("glow", 16, 16, 16, UI, alpha=0.5), circle(16, 16, 10, fill=UI),
            circle(16, 16, 14, fill="none", stroke=W, stroke_width=1.5, stroke_opacity=0.6)]


@model("ui", "progress_bar_frame", 512, 32, "Рамка полосы прогресса уровня.", tags=["ui", "stretch-x"])
def _bar_frame():
    return [rect(2, 6, 508, 20, rx=10, fill=NEU, fill_opacity=0.7, stroke=UI, stroke_width=2.5)]


@model("ui", "progress_bar_fill", 512, 32, "Заливка полосы прогресса (обрезать по доле пройденного).",
       tags=["ui", "stretch-x"])
def _bar_fill():
    return [linear("fill", 0, 0, 1, 0, (0, UI, 1), (1, PL, 1)), rect(6, 10, 500, 12, rx=6, fill="url(#fill)"),
            rect(12, 12, 488, 2.5, rx=1.25, fill=W, fill_opacity=0.35)]


@model("ui", "checkpoint_marker", 64, 64, "Флажок контрольной точки.", tags=["ui"])
def _checkpoint():
    return [glow("glow", 32, 32, 32, UI, alpha=0.25), ellipse(22, 56, 12, 3, fill=UI, fill_opacity=0.5),
            rect(20, 8, 4, 48, rx=2, fill=W, fill_opacity=0.9),
            poly([(24, 10), (52, 20), (24, 30)], fill=UI, stroke=W, stroke_opacity=0.5, stroke_width=1.5,
                 stroke_linejoin="round")]


@model("ui", "level_node", 64, 64, "Узел уровня на карте: открыт.", tags=["ui", "pulse"])
def _level_node():
    return [glow("glow", 32, 32, 32, UI, alpha=0.35), circle(32, 32, 22, fill=NEU, stroke=UI, stroke_width=3),
            circle(32, 32, 10, fill=PL)]


@model("ui", "level_node_cleared", 64, 64, "Узел уровня: пройден.", tags=["ui"])
def _level_cleared():
    return [glow("glow", 32, 32, 32, PL, alpha=0.3), circle(32, 32, 22, fill=NEU, stroke=PL, stroke_width=3),
            polyline([(22, 33), (29, 40), (43, 24)], stroke=PL, stroke_width=4.5, stroke_linecap="round",
                     stroke_linejoin="round")]


@model("ui", "level_node_locked", 64, 64, "Узел уровня: закрыт.", tags=["ui"])
def _level_locked():
    return [circle(32, 32, 22, fill=NEU, stroke=NEU_L, stroke_width=3),
            rect(24, 30, 16, 13, rx=2, fill=NEU_L),
            path("M27,30 V26 A5 5 0 0 1 37,26 V30", fill="none", stroke=NEU_L, stroke_width=3)]


# ---------------------------------------------------------------------------
# Сборка


def svg_doc(entry, body):
    w, h = entry["w"], entry["h"]
    inner = "\n  ".join(flatten(body))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <title>{html.escape(entry["name"])}</title>\n  {inner}\n</svg>\n')


def anim_class(tags):
    for t in ANIMATION_TAGS:
        if t in tags:
            return f"a-{t}"
    return ""


def build_gallery(entries):
    swatches = "".join(
        f'<span class="sw"><i style="background:{v}"></i>{k}<code>{v}</code></span>' for k, v in PALETTE.items())
    sections = []
    for cat, (title, about) in CATEGORIES.items():
        items = [e for e in entries if e["category"] == cat]
        tiles = []
        for e in items:
            badge = '<i class="bad">урон</i>' if e["harmful"] else '<i class="safe">без урона</i>'
            tiles.append(
                f'<figure class="tile"><div class="stage"><img class="{anim_class(e["tags"])}" '
                f'src="{e["svg"]}" alt="{e["id"]}" loading="lazy"></div>'
                f'<figcaption><b>{e["id"]}</b><span class="meta">{e["size"][0]}×{e["size"][1]} · {badge}</span>'
                f'<span class="desc">{html.escape(e["description"])}</span></figcaption></figure>')
        sections.append(f'<section><h2>{title} <small>{len(items)}</small></h2><p>{about}</p>'
                        f'<div class="grid">{"".join(tiles)}</div></section>')
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>2D-модели для ритм-игры</title>
<style>
  :root {{ color-scheme: dark; --bg: {BG}; --card: #141833; --line: #262c55; --text: #E8EAFF; --muted: #9AA0C8; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--text); font: 15px/1.45 system-ui, sans-serif; }}
  header, section {{ max-width: 1240px; margin: 0 auto; padding: 24px 20px 0; }}
  h1 {{ margin: 8px 0 4px; font-size: 28px; }}
  h2 {{ margin: 28px 0 2px; font-size: 21px; }}
  h2 small {{ color: var(--muted); font-weight: 400; font-size: 15px; }}
  p {{ color: var(--muted); margin: 4px 0 14px; }}
  .controls {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 14px 0; }}
  button {{ background: var(--card); color: var(--text); border: 1px solid var(--line); border-radius: 8px;
           padding: 7px 12px; font: inherit; cursor: pointer; }}
  .palette {{ display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 13px; color: var(--muted); }}
  .sw {{ display: inline-flex; align-items: center; gap: 6px; }}
  .sw i {{ width: 14px; height: 14px; border-radius: 4px; display: inline-block; border: 1px solid #fff3; }}
  .sw code {{ color: #6f76a8; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 12px; }}
  .tile {{ margin: 0; background: var(--card); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }}
  .stage {{ height: 150px; display: grid; place-items: center; padding: 12px; overflow: hidden; }}
  body.checker .stage {{ background: repeating-conic-gradient(#1d2242 0 25%, #151933 0 50%) 0 0 / 20px 20px; }}
  .stage img {{ max-width: 100%; max-height: 126px; }}
  figcaption {{ padding: 8px 10px 10px; border-top: 1px solid var(--line); display: grid; gap: 2px; }}
  figcaption b {{ font: 600 13px ui-monospace, monospace; }}
  .meta {{ font-size: 12px; color: var(--muted); }}
  .desc {{ font-size: 12.5px; color: #c4c8ea; }}
  .bad {{ color: {H}; font-style: normal; }}
  .safe {{ color: {PL}; font-style: normal; }}
  footer {{ max-width: 1240px; margin: 32px auto; padding: 0 20px 40px; color: var(--muted); font-size: 13px; }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  @keyframes pulse {{ 0%, 100% {{ transform: scale(1); }} 12% {{ transform: scale(1.14); }} 40% {{ transform: scale(1); }} }}
  @keyframes expand {{ 0% {{ transform: scale(.25); opacity: 1; }} 75% {{ opacity: .9; }} 100% {{ transform: scale(1); opacity: 0; }} }}
  @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: .3; }} }}
  @keyframes twinkle {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .45; }} }}
  @keyframes flicker {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .8; }} }}
  .a-spin {{ animation: spin 3s linear infinite; }}
  .a-pulse {{ animation: pulse .6s ease-out infinite; }}
  .a-expand {{ animation: expand 1.2s ease-out infinite; }}
  .a-blink {{ animation: blink .6s steps(1) infinite; }}
  .a-twinkle {{ animation: twinkle 2.4s ease-in-out infinite; }}
  .a-flicker {{ animation: flicker .12s linear infinite; }}
  body.paused img {{ animation-play-state: paused; }}
</style>
</head>
<body>
<header>
  <h1>2D-модели для ритм-игры с уворотами</h1>
  <p>{len(entries)} моделей в SVG и PNG. Оранжево-красное наносит урон, мятное — игрок, фиолетовое — интерфейс.
  Анимация в галерее показывает, как модель обычно двигается в игре (темп 100 ударов в минуту).</p>
  <div class="controls">
    <button onclick="document.body.classList.toggle('paused')">Пауза / запуск анимации</button>
    <button onclick="document.body.classList.toggle('checker')">Фон: тёмный / шахматка</button>
  </div>
  <div class="palette">{swatches}</div>
</header>
{"".join(sections)}
<footer>Собрано скриптом <code>models/tools/generate.py</code>. Описание, размеры и хитбоксы — в <code>manifest.json</code>.</footer>
</body>
</html>
"""


README_HEAD = """# 2D-модели для ритм-игры с уворотами

Набор геометрических 2D-моделей, из которых можно собрать игру в жанре «ритм + bullet hell»:
игрок уворачивается от фигур, которые появляются и бьют в такт музыке.

![Превью всех моделей](preview.png)

Открой `index.html` в браузере: там галерея с анимацией и описанием каждой модели.

## Что внутри

| Папка | Что там |
|---|---|
{folders}
| `png/` | PNG-версии всех моделей (копия структуры папок выше) |
| `manifest.json` | список моделей: файл, размер, точка привязки, хитбокс, теги, описание |
| `palette.json` | палитра |
| `index.html` | галерея для просмотра |
| `tools/` | скрипты, которые всё это генерируют |

Всего моделей: **{total}**.

## Правила набора

- **Цвет = смысл.** Всё оранжево-красное (`hazard`) наносит урон. Мятное — игрок. Фиолетовое — интерфейс.
  Бледно-голубые луны и звёзды — фон.
- **Предупреждение → удар.** У атак есть пары `*_telegraph` / `*_active`. Предупреждение безопасно:
  покажи его за 1–2 такта, потом замени на активную версию.
- **Точка привязки (`anchor`)** — центр картинки, если в манифесте не указано другое. Вокруг неё вращают.
  Исключения: конусы (`cone_*`, вершина слева), рука босса (`boss_arm`, сустав), веер пуль (`bullet_fan`),
  след рывка (`player_dash_trail`, правый край).
- **Направление.** Направленные модели (тег `directional`: пули, ракеты, стрелки) смотрят вправо, по оси +X.
  Чтобы пуля летела под углом, просто поверни спрайт на этот угол.
- **Растяжение.** Модели с тегом `stretch-x` / `stretch-y` (лазеры, колонны, ряды шипов, полоса прогресса)
  можно тянуть по ширине или высоте.
- **Хитбоксы** в `manifest.json` заданы в пикселях относительно точки привязки:
  `circle` (r), `rect` (w, h, angle), `ring` (r, thickness, arc — сектор в градусах), `sector` (конус),
  `poly` (многоугольник), `polyline` (ломаная с толщиной). Обычно хитбокс чуть меньше картинки — так честнее.

## Как пересобрать

```bash
python3 models/tools/generate.py   # SVG, manifest.json, palette.json, index.html, README.md
node models/tools/render_png.mjs   # PNG и preview.png (нужен Node и Playwright)
node models/tools/render_png.mjs 2 # PNG в двойном размере (для чётких спрайтов)
```

Цвета меняются в `PALETTE` в начале `tools/generate.py`, формы — в функциях моделей ниже.

## Пример: pygame

```python
import json
import pygame

pygame.init()
screen = pygame.display.set_mode((960, 540))
manifest = json.load(open("models/manifest.json", encoding="utf-8"))
sprites = {{m["id"]: pygame.image.load("models/" + m["png"]).convert_alpha() for m in manifest["models"]}}


def draw(sprite_id, x, y, angle=0.0, scale=1.0):
    image = pygame.transform.rotozoom(sprites[sprite_id], -angle, scale)
    screen.blit(image, image.get_rect(center=(x, y)))


screen.fill((11, 13, 26))
draw("moon_full", 480, 270)
draw("orb_small", 300, 200)
draw("laser_active", 480, 420)
pygame.display.flip()
```

## Список моделей
"""


def build_readme(entries):
    folders = "\n".join(f"| `{cat}/` | {title}: {about} |" for cat, (title, about) in CATEGORIES.items())
    out = [README_HEAD.format(folders=folders, total=len(entries))]
    for cat, (title, _) in CATEGORIES.items():
        out.append(f"\n### {title}\n\n| Модель | Размер | Урон | Описание |\n|---|---|---|---|")
        for e in entries:
            if e["category"] == cat:
                out.append(f"| [`{e['id']}`]({e['svg']}) | {e['size'][0]}×{e['size'][1]} | "
                           f"{'да' if e['harmful'] else '—'} | {e['description']} |")
    return "\n".join(out) + "\n"


def main():
    for cat in CATEGORIES:
        shutil.rmtree(OUT / cat, ignore_errors=True)
        (OUT / cat).mkdir(parents=True)

    names = [e["name"] for e in REGISTRY]
    dupes = {x for x in names if names.count(x) > 1}
    assert not dupes, f"повторяются имена: {dupes}"

    entries = []
    for e in REGISTRY:
        svg_rel = f"{e['category']}/{e['name']}.svg"
        (OUT / svg_rel).write_text(svg_doc(e, e["fn"]()), encoding="utf-8")
        ax, ay = e["anchor"][0] * e["w"], e["anchor"][1] * e["h"]
        entries.append({
            "id": e["name"],
            "category": e["category"],
            "svg": svg_rel,
            "png": f"png/{e['category']}/{e['name']}.png",
            "size": [e["w"], e["h"]],
            "anchor": [round(a, 4) for a in e["anchor"]],
            "harmful": e["harmful"],
            "hitbox": finalize_hitbox(e["hitbox"], ax, ay),
            "tags": e["tags"],
            "description": e["desc"],
        })

    manifest = {
        "version": 1,
        "conventions": {
            "anchor": "доля ширины и высоты; по умолчанию центр [0.5, 0.5]",
            "direction": "направленные модели смотрят вправо (+X)",
            "hitbox_units": "пиксели относительно точки привязки",
            "harmful": "true — касание наносит урон игроку",
        },
        "categories": {k: {"title": v[0], "description": v[1]} for k, v in CATEGORIES.items()},
        "models": entries,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "palette.json").write_text(json.dumps(PALETTE, indent=2) + "\n", encoding="utf-8")
    (OUT / "index.html").write_text(build_gallery(entries), encoding="utf-8")
    (OUT / "README.md").write_text(build_readme(entries), encoding="utf-8")

    by_cat = {c: sum(1 for e in entries if e["category"] == c) for c in CATEGORIES}
    print(f"Готово: {len(entries)} моделей — " + ", ".join(f"{c}: {k}" for c, k in by_cat.items()))


if __name__ == "__main__":
    main()
