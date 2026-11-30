"""Пиксельные спрайты для «Lost Way Home».

Каждая модель — функция, которая рисует на маленьком холсте Canvas.
Правила: всё, что бьёт игрока, — красно-оранжевое с тёмно-красным контуром;
игрок — тёплый жёлтый огонёк; направленные модели смотрят вправо (+X).
"""
from __future__ import annotations

import math
import random

from pixel import (Canvas, T_circle, T_diff, T_ellipse, T_inter, T_line, T_poly, T_polyline, T_rect, T_ring,
                   T_union, polar, regular, rotate_points, star)

O, INK, INKL = "outline", "ink", "ink_light"
HZD, HZ2, HZ, HOT, CORE = "hazard_dark", "hazard_deep", "hazard", "hazard_hot", "hazard_core"
PLD, PLS, PLC, PLL = "player_dark", "player_shade", "player", "player_light"
ML, M, MS, MD, MN = "moon_light", "moon", "moon_shade", "moon_dark", "moon_night"
UI, UID = "ui", "ui_dark"

CATEGORIES = {
    "backgrounds": ("Фоны", "Сцены 320×180 по мотивам фото: туманная дорога днём и ночью, зелёный коридор."),
    "celestial": ("Луна и небо", "Луна во всех фазах, опасная луна, лунный серп, затмение, звёзды, метеоры."),
    "particles": ("Частицы — маленькие атаки", "Пули, осколки, ноты, полумесяцы, стекло. Летят пачками."),
    "attacks": ("Атаки", "Лазеры, стены, шипы, волны, взрывы, машина, фары, лампы. Многие — парой «предупреждение → удар»."),
    "bosses": ("Боссы", "Ядра, оболочки, руки, лунный босс, тени-преследователи, фонарь и табличка выхода."),
    "player": ("Игрок", "Огонёк, фигуры, цвета для кооператива, состояния: урон, щит, призрак, рывок."),
    "props": ("Окружение", "Фонари, дома, скамейка, забор, деревья в тумане, шкафчики, двери, таблички."),
    "fx": ("Эффекты", "Свечения, вспышки, искры, клочья тумана, дождь. Урона не наносят."),
    "ui": ("Интерфейс", "Здоровье, такт, прогресс, дом-цель, ключ, метки на карте."),
}

REGISTRY: list[dict] = []


def model(category, name, w, h, desc, *, harmful=False, hitbox=None, tags=(), anchor=(0.5, 0.5)):
    def deco(fn):
        REGISTRY.append(dict(category=category, name=name, w=w, h=h, desc=desc, harmful=harmful,
                             hitbox=hitbox, tags=list(tags), anchor=list(anchor), fn=fn))
        return fn
    return deco


# Хитбоксы задаются в пикселях картинки; в манифест попадают относительно anchor.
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


def blob(cx, cy, r, count, seed, jitter=0.3):
    rng = random.Random(seed)
    step = 360 / count
    return [polar(cx, cy, r * (1 - jitter * rng.random()), i * step + rng.uniform(-0.3, 0.3) * step)
            for i in range(count)]


def hazard_body(cv, test, glow=None):
    """Типовая «опасная» заливка: объём, контур, по желанию — свечение (cx, cy, r0, r1)."""
    cv.shade(test, HZ, HOT, HZ2)
    cv.outline(HZD)
    if glow:
        cv.glow(*glow, HZ, 0.45)
    return cv


# ===========================================================================
# ЛУНА И НЕБО
# ===========================================================================

CRATERS = [(-30, -22, 16), (24, -38, 10), (30, 18, 20), (-22, 34, 11), (-52, 4, 8),
           (2, -4, 6), (56, -10, 6), (-4, 62, 7), (-56, -32, 6), (-40, -56, 5)]


def moon(k=1.0, rot=-20.0, hazard=False, R=21.0, size=64, halo=True):
    cv = Canvas(size, size)
    c = size / 2
    light, base, shade, dark = (CORE, HOT, HZ, HZ2) if hazard else (ML, M, MS, MD)
    night = HZD if hazard else MN
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    disc = T_circle(c, c, R)

    def lit(x, y):
        if not disc(x, y):
            return False
        if k >= 1:
            return True
        dx, dy = x - c, y - c
        lx, ly = dx * ca + dy * sa, -dx * sa + dy * ca
        return lx <= k * math.sqrt(max(0.0, R * R - ly * ly))

    if k < 1:
        cv.fill(disc, night)
    cv.fill(lit, base)
    cv.fill(T_inter(lit, T_diff(disc, T_circle(c - 2.4, c - 2.4, R))), shade)
    cv.fill(T_inter(lit, T_diff(disc, T_circle(c + 1.6, c + 1.6, R))), light)
    if k < 1:
        cv.fill(lambda x, y: lit(x, y) and not lit(x + 2 * ca, y + 2 * sa), shade)
    s = R / 92
    for x, y, r in CRATERS:
        x, y, r = c + x * s, c + y * s, max(1.2, r * s)
        ok = all(lit(x + (r + 1) * math.cos(t), y + (r + 1) * math.sin(t)) for t in [i * math.pi / 4 for i in range(8)])
        if ok:
            cv.fill(T_circle(x, y, r), shade)
            cv.fill(T_diff(T_circle(x, y, r), T_circle(x + 1, y + 1, r)), dark)
    if halo:
        cv.glow(c, c, R + 0.5, R + 9, base if not hazard else HZ, 0.42)
    return cv


model("celestial", "moon_full", 64, 64, "Полная луна с кратерами и ореолом. Фон ночных уровней.",
      tags=["decor", "twinkle"])(lambda: moon(1, 0))
model("celestial", "moon_gibbous", 64, 64, "Почти полная луна.", tags=["decor"])(lambda: moon(0.5))
model("celestial", "moon_half", 64, 64, "Половина луны.", tags=["decor"])(lambda: moon(0))
model("celestial", "moon_crescent", 64, 64, "Лунный серп.", tags=["decor"])(lambda: moon(-0.55))
model("celestial", "moon_thin_crescent", 64, 64, "Тонкий молодой месяц.", tags=["decor"])(lambda: moon(-0.8))


@model("celestial", "moon_hazard", 64, 64, "Раскалённая луна с трещинами: катится или падает как крупная атака.",
       harmful=True, hitbox=[hb_circle(21)], tags=["spin"])
def _moon_hazard():
    cv = moon(1, 0, hazard=True, halo=False)
    for pts in [[(30, 30), (24, 27), (19, 29)], [(30, 30), (33, 37), (31, 45)], [(30, 30), (39, 27), (46, 21)],
                [(33, 37), (41, 40)]]:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            cv.bline(x0, y0, x1, y1, CORE)
    cv.outline(HZD)
    cv.glow(32, 32, 22.5, 30, HZ, 0.45)
    return cv


@model("celestial", "moon_sickle", 64, 64, "Опасный лунный серп: вращается и летит через арену.", harmful=True,
       hitbox=[hb_circle(10, 18, 32)], tags=["spin"])
def _moon_sickle():
    cv = Canvas(64, 64)
    crescent = T_diff(T_circle(32, 32, 22), T_circle(43, 32, 19))
    cv.shade(crescent, HZ, HOT, HZ2)
    cv.fill(T_inter(crescent, T_diff(T_circle(30, 32, 18), T_circle(33, 32, 18))), CORE, density=0.6)
    cv.outline(HZD)
    cv.glow(32, 32, 22, 28, HZ, 0.4, arc=(95, 265))
    return cv


@model("celestial", "moon_eclipse", 64, 64, "Затмение: тёмный диск с огненной короной. Фон для фазы босса.",
       tags=["decor", "pulse"])
def _moon_eclipse():
    cv = Canvas(64, 64)
    cv.fill(T_circle(32, 32, 20), MN)
    for x, y, r in CRATERS[:6]:
        cv.fill(T_circle(32 + x * 0.21, 32 + y * 0.21, max(1.2, r * 0.21)), INKL)
    cv.fill(T_ring(32, 32, 21, 19.6), ML)
    cv.fill(T_ring(32, 32, 23, 21), CORE)
    cv.glow(32, 32, 23, 27, HOT, 0.75)
    cv.glow(32, 32, 25, 31.5, HZ, 0.45)
    return cv


def moon_fragment(seed):
    cv = Canvas(24, 24)
    test = T_poly(blob(12, 12, 9.5, 6, seed, jitter=0.45))
    cv.shade(test, M, ML, MS)
    rng = random.Random(seed)
    x, y = polar(12, 12, rng.uniform(1, 3), rng.uniform(0, 360))
    cv.fill(T_inter(test, T_circle(x, y, 2.2)), MS)
    cv.outline(MD)
    return cv


for _i in range(1, 4):
    model("celestial", f"moon_fragment_{_i}", 24, 24, "Обломок разбитой луны (декор после взрыва).",
          tags=["decor", "spin"])(lambda s=_i: moon_fragment(40 + s))

STAR_MAP = {"w": ML, "m": M, "s": MS}
model("celestial", "star_tiny", 3, 3, "Крошечная звезда для фона.", tags=["decor", "twinkle"])(
    lambda: Canvas(3, 3).ascii([".s.", "sws", ".s."], STAR_MAP))
model("celestial", "star_small", 5, 5, "Маленькая звезда.", tags=["decor", "twinkle"])(
    lambda: Canvas(5, 5).ascii(["..s..", "..m..", "smwms", "..m..", "..s.."], STAR_MAP))
model("celestial", "star_4point", 9, 9, "Звезда-блик с четырьмя лучами.", tags=["decor", "twinkle"])(
    lambda: Canvas(9, 9).ascii(["....s....", "....m....", "....m....", "...mwm...", "smmwwwmms",
                                "...mwm...", "....m....", "....m....", "....s...."], STAR_MAP))


@model("celestial", "falling_star", 48, 16, "Падающая звезда, летит вправо. Опасна голова.", harmful=True,
       hitbox=[hb_circle(3, 41, 8)], tags=["directional"])
def _falling_star():
    cv = Canvas(48, 16)
    cv.fill(T_poly([(40, 5), (4, 7.4), (2, 8), (4, 8.6), (40, 11)]), HOT, density=lambda x, y: (x / 40) ** 1.4)
    cv.fill(T_poly([(40, 7), (14, 7.6), (14, 8.4), (40, 9)]), CORE, density=lambda x, y: (x / 40) ** 2)
    cv.shade(T_circle(41, 8, 3.2), HZ, CORE, HZ2)
    cv.put(40, 7, CORE)
    cv.put(41, 7, CORE)
    cv.outline(HZD)
    return cv


def meteor(seed):
    cv = Canvas(24, 24)
    test = T_poly(blob(12, 12, 9, 8, seed, jitter=0.25))
    cv.shade(test, HZ, HOT, HZ2)
    rng = random.Random(seed * 3)
    for _ in range(2):
        x, y = polar(12, 12, rng.uniform(1, 4), rng.uniform(0, 360))
        cv.fill(T_inter(test, T_circle(x, y, 1.6)), HZ2)
    return cv.outline(HZD)


for _i in range(1, 4):
    model("celestial", f"meteor_{_i}", 24, 24, "Раскалённый метеор: падает и вращается.", harmful=True,
          hitbox=[hb_circle(8)], tags=["spin"])(lambda s=_i: meteor(s))


# ===========================================================================
# ЧАСТИЦЫ — маленькие атаки
# ===========================================================================


@model("particles", "orb_small", 8, 8, "Маленькая пуля — основной снаряд.", harmful=True, hitbox=[hb_circle(2.5)],
       tags=["bullet"])
def _orb_small():
    cv = Canvas(8, 8)
    cv.fill(T_circle(4, 4, 2.9), HZ)
    cv.fill(T_circle(4, 4, 1.5), CORE)
    return cv.outline(HZD)


@model("particles", "orb_medium", 16, 16, "Средняя пуля.", harmful=True, hitbox=[hb_circle(5)], tags=["bullet"])
def _orb_medium():
    cv = Canvas(16, 16)
    cv.fill(T_circle(8, 8, 5.4), HZ)
    cv.fill(T_circle(8, 8, 3.6), HOT)
    cv.fill(T_circle(7.6, 7.6, 2.1), CORE)
    cv.outline(HZD)
    cv.glow(8, 8, 6.5, 8, HZ, 0.5)
    return cv


@model("particles", "orb_large", 32, 32, "Крупный шар: при ударе распадается на мелкие пули.", harmful=True,
       hitbox=[hb_circle(11)], tags=["bullet", "pulse"])
def _orb_large():
    cv = Canvas(32, 32)
    cv.shade(T_circle(16, 16, 11), HZ, HOT, HZ2)
    cv.fill(T_ring(16, 16, 8.2, 6.8), HOT)
    cv.fill(T_circle(16, 16, 4.6), CORE)
    cv.pixels([(13, 12), (12, 13)], CORE)
    cv.outline(HZD)
    cv.glow(16, 16, 12.5, 16, HZ, 0.45)
    return cv


def pellet(test, extra=()):
    cv = Canvas(8, 8)
    cv.fill(test, HZ)
    cv.pixels(extra, CORE)
    return cv.outline(HZD)


model("particles", "pellet_round", 8, 8, "Круглая «твёрдая» пуля.", harmful=True, hitbox=[hb_circle(2.5)],
      tags=["bullet"])(lambda: pellet(T_circle(4, 4, 2.8), [(3, 3)]))
model("particles", "pellet_square", 8, 8, "Квадратная пуля.", harmful=True, hitbox=[hb_rect(4, 4)],
      tags=["bullet", "spin"])(lambda: pellet(T_rect(2, 2, 4, 4), [(2, 2)]))
model("particles", "pellet_diamond", 8, 8, "Ромбовидная пуля.", harmful=True, hitbox=[hb_circle(2.5)],
      tags=["bullet", "spin"])(lambda: pellet(lambda x, y: abs(x - 4) + abs(y - 4) <= 3.1, [(3, 3)]))
model("particles", "pellet_triangle", 8, 8, "Треугольная пуля, остриё по направлению полёта.", harmful=True,
      hitbox=[hb_circle(2.5)], tags=["bullet", "directional"])(
    lambda: pellet(T_poly([(7, 4), (1.2, 1), (1.2, 7)]), [(2, 3)]))
model("particles", "pellet_hex", 8, 8, "Шестиугольная пуля.", harmful=True, hitbox=[hb_circle(2.5)],
      tags=["bullet", "spin"])(lambda: pellet(T_poly(regular(4, 4, 3.3, 6, rot=0)), [(3, 3)]))

SPARK_MAP = {"r": HZ, "h": HOT, "C": CORE}
model("particles", "spark", 7, 7, "Искра: крошечный быстрый снаряд.", harmful=True, hitbox=[hb_circle(1.5)],
      tags=["bullet", "twinkle"])(lambda: Canvas(7, 7).ascii(
          ["...r...", "...h...", "..rhr..", "rhhChhr", "..rhr..", "...h...", "...r..."], SPARK_MAP))


def shard(pts):
    cv = Canvas(12, 12)
    cv.shade(T_poly(pts), HZ, CORE, HZ2)
    return cv.outline(HZD)


for _i, _pts in enumerate([[(11.5, 6), (1.5, 2.5), (4, 6), (1.5, 9.5)], [(11.5, 6), (1, 4), (1, 8)],
                           [(11.5, 5.5), (2, 2.5), (4.5, 7), (1, 9.5)]], start=1):
    model("particles", f"shard_{_i}", 12, 12, "Острый осколок, летит остриём вперёд.", harmful=True,
          hitbox=[hb_rect(8, 3)], tags=["bullet", "directional"])(lambda p=_pts: shard(p))


@model("particles", "needle", 16, 5, "Игла: длинный тонкий снаряд для быстрых очередей.", harmful=True,
       hitbox=[hb_rect(13, 2)], tags=["bullet", "directional"])
def _needle():
    cv = Canvas(16, 5)
    cv.fill(T_poly([(15, 2.5), (6, 1), (1, 2.5), (6, 4)]), HZ)
    cv.hline(4, 13, 2, CORE)
    return cv.outline(HZD)


@model("particles", "ring_bullet", 12, 12, "Пуля-кольцо.", harmful=True, hitbox=[hb_circle(4.5)],
       tags=["bullet", "pulse"])
def _ring_bullet():
    cv = Canvas(12, 12)
    cv.fill(T_ring(6, 6, 4.6, 2.6), HZ)
    cv.fill(T_ring(6, 6, 4.6, 3.8, arc=(180, 270)), CORE)
    return cv.outline(HZD)


@model("particles", "star_bullet", 12, 12, "Звезда-пуля, вращается в полёте.", harmful=True, hitbox=[hb_circle(3.5)],
       tags=["bullet", "spin"])
def _star_bullet():
    cv = Canvas(12, 12)
    cv.shade(T_poly(star(6, 6.4, 5.6, 2.6, 5)), HZ, HOT, HZ2)
    cv.put(5, 6, CORE)
    cv.put(6, 6, CORE)
    return cv.outline(HZD)


@model("particles", "arrow_bullet", 12, 12, "Стрела-пуля.", harmful=True, hitbox=[hb_rect(9, 3)],
       tags=["bullet", "directional"])
def _arrow_bullet():
    cv = Canvas(12, 12)
    cv.fill(T_poly([(11, 6), (6.5, 1.8), (6.5, 4.6), (1, 4.6), (1, 7.4), (6.5, 7.4), (6.5, 10.2)]), HZ)
    cv.hline(2, 8, 5, HOT)
    cv.put(9, 5, CORE)
    return cv.outline(HZD)


@model("particles", "plus_bullet", 9, 9, "Пуля-крестик.", harmful=True, hitbox=[hb_circle(3)], tags=["bullet", "spin"])
def _plus_bullet():
    cv = Canvas(9, 9)
    cv.fill(T_union(T_rect(3, 1, 3, 7), T_rect(1, 3, 7, 3)), HZ)
    cv.put(4, 4, CORE)
    return cv.outline(HZD)


NOTE_MAP = {"o": HZD, "r": HZ, "h": HOT, "C": CORE}
model("particles", "note_bullet", 12, 12, "Пуля-нота: летит в ритм музыки.", harmful=True, hitbox=[hb_circle(3.5)],
      tags=["bullet", "pulse"])(lambda: Canvas(12, 12).ascii([
          "......oo....",
          "......orooo.",
          "......orhhro",
          "......oroohro",
          "......oro..o",
          "......oro...",
          "...ooooro...",
          "..orrhhro...",
          ".orhCChro...",
          ".orrhhrro...",
          "..orrrro....",
          "...oooo.....",
      ], NOTE_MAP))
model("particles", "double_note_bullet", 16, 14, "Двойная нота (две восьмые).", harmful=True,
      hitbox=[hb_circle(6)], tags=["bullet", "pulse"])(lambda: Canvas(16, 14).ascii([
          "..........oooo..",
          "....oooooorrhro.",
          "....orhhrrrrrro.",
          "....orrrrooooro.",
          "....orooo...oro.",
          "....oro.....oro.",
          "....oro.....oro.",
          "....oro..ooooro.",
          "....oro.orrhhro.",
          ".ooooro.orhChro.",
          "orrhhro.orrrrro.",
          "orhChro..ooooo..",
          "orrrrro.........",
          ".ooooo..........",
      ], NOTE_MAP))


@model("particles", "crescent_bullet", 12, 12, "Пуля-полумесяц, выпуклой стороной вперёд.", harmful=True,
       hitbox=[hb_circle(3.5)], tags=["bullet", "directional"])
def _crescent_bullet():
    cv = Canvas(12, 12)
    cv.shade(T_diff(T_circle(6, 6, 4.8), T_circle(3.6, 6, 4.2)), HZ, CORE, HZ2, lx=1, ly=-1)
    return cv.outline(HZD)


@model("particles", "streak", 16, 5, "Светящийся росчерк — быстрая пуля с хвостом.", harmful=True,
       hitbox=[hb_circle(1.5, 13.5, 2.5)], tags=["bullet", "directional"])
def _streak():
    cv = Canvas(16, 5)
    cv.fill(T_rect(0, 2, 13, 1), HOT, density=lambda x, y: x / 12)
    cv.fill(T_union(T_rect(5, 1, 8, 1), T_rect(5, 3, 8, 1)), HZ, density=lambda x, y: (x - 4) / 10)
    cv.fill(T_circle(13.5, 2.5, 1.9), HZ)
    cv.pixels([(13, 2), (14, 2)], CORE)
    return cv


@model("particles", "bubble", 12, 12, "Пузырь-пуля.", harmful=True, hitbox=[hb_circle(5)], tags=["bullet", "pulse"])
def _bubble():
    cv = Canvas(12, 12)
    cv.fill(T_ring(6, 6, 5.6, 4.4), HZ)
    cv.fill(T_ring(6, 6, 4.4, 3.6), HZ2, density=0.5)
    cv.pixels([(4, 3), (3, 4)], CORE)
    return cv


for _i in range(1, 3):
    model("particles", f"glass_shard_{_i}", 10, 10, "Осколок разбитого стекла (из окон и ламп коридора).",
          harmful=True, hitbox=[hb_circle(3)], tags=["bullet", "spin"])(
        lambda s=_i: Canvas(10, 10).shade(T_poly(blob(5, 5, 4.4, 3, s * 7, jitter=0.2)), CORE, ML, HOT).outline(HZ))


@model("particles", "static_pixel", 6, 6, "Сбой-помеха: пиксельный глюк, летит рывками.", harmful=True,
       hitbox=[hb_rect(4, 4)], tags=["bullet", "flicker"])
def _static_pixel():
    return Canvas(6, 6).ascii(["rC.r..", "hrrhr.", ".rCrrh", "rrhrC.", ".hrrr.", "r..rh."], SPARK_MAP)


for _i in range(1, 5):
    model("particles", f"debris_{_i}", 6, 6, "Обломок после взрыва (без урона).", tags=["fx", "spin"])(
        lambda s=_i: Canvas(6, 6).fill(T_poly(blob(3, 3, 2.6, 3 + s % 3, s * 5, jitter=0.4)), HOT if s % 2 else HZ))


# ===========================================================================
# АТАКИ
# ===========================================================================


def telegraph_band(w, h, y0, y1, stripes=True):
    cv = Canvas(w, h)
    if stripes and y1 - y0 > 12:
        cv.fill(lambda x, y: y0 < y < y1 and ((int(x) + int(y)) // 4) % 2 == 0, HZ2, density=0.45)
    cv.fill(T_rect(0, y0 + 1, w, y1 - y0 - 1), HZD, density=0.25, under=True)
    cv.hline(0, w - 1, int(y0), HZ, dash=(6, 4))
    cv.hline(0, w - 1, int(y1), HZ, dash=(6, 4))
    return cv


def beam(w, h, rows):
    """Луч по слоям: rows — список (половина толщины, цвет, плотность) от края к центру."""
    cv = Canvas(w, h)
    c = h / 2
    for half, color, dens in rows:
        cv.fill(T_rect(0, c - half, w, half * 2), color, density=dens)
    return cv


LASER_ROWS = [(7, HZ, 0.35), (5, HZ2, None), (4, HZ, None), (2.6, HOT, None), (1, CORE, None)]
THICK_ROWS = [(21, HZ, 0.35), (16, HZ2, None), (14.5, HZ, None), (10, HOT, None), (6, CORE, None)]

model("attacks", "laser_telegraph", 128, 16, "Предупреждение о лазере: пунктир там, где через такт ударит луч.",
      tags=["telegraph", "blink", "stretch-x"])(lambda: telegraph_band(128, 16, 4, 11))
model("attacks", "laser_active", 128, 16, "Лазерный луч. Тянется по ширине.", harmful=True,
      hitbox=[hb_rect(128, 8)], tags=["beam", "flicker", "stretch-x"])(lambda: beam(128, 16, LASER_ROWS))
model("attacks", "laser_thick_telegraph", 128, 48, "Предупреждение о толстом лазере.",
      tags=["telegraph", "blink", "stretch-x"])(lambda: telegraph_band(128, 48, 6, 41))
model("attacks", "laser_thick_active", 128, 48, "Толстый лазер на треть экрана.", harmful=True,
      hitbox=[hb_rect(128, 30)], tags=["beam", "flicker", "stretch-x"])(lambda: beam(128, 48, THICK_ROWS))


@model("attacks", "laser_emitter", 24, 24, "Излучатель лазера: стоит в начале луча и крутится перед выстрелом.",
       harmful=True, hitbox=[hb_circle(6)], tags=["spin"])
def _emitter():
    cv = Canvas(24, 24)
    cv.fill(T_ring(12, 12, 9.6, 8.2), HZ)
    for i in range(6):
        x, y = polar(12, 12, 10.6, i * 60)
        cv.put(int(x), int(y), HOT)
    cv.shade(T_circle(12, 12, 5), HZ, HOT, HZ2)
    cv.fill(T_circle(12, 12, 2.4), CORE)
    cv.outline(HZD)
    return cv


def cross(active):
    cv = Canvas(128, 128)
    if active:
        for half, color, dens in LASER_ROWS:
            cv.fill(T_union(T_rect(0, 64 - half, 128, half * 2), T_rect(64 - half, 0, half * 2, 128)), color, density=dens)
        cv.fill(T_poly(star(64, 64, 14, 3, 4, rot=-45)), CORE)
        cv.fill(T_circle(64, 64, 5), CORE)
    else:
        a = telegraph_band(128, 128, 58, 69)
        cv.blit(a, 0, 0)
        for y in range(128):
            for x in range(128):
                c = a.px[x][y]
                if c is not None:
                    cv.put(x, y, c)
    return cv


model("attacks", "cross_laser_telegraph", 128, 128, "Предупреждение о лазерном кресте.",
      tags=["telegraph", "blink"])(lambda: cross(False))
model("attacks", "cross_laser_active", 128, 128, "Лазерный крест со вспышкой в центре. Часто вращается.",
      harmful=True, hitbox=[hb_rect(128, 8), hb_rect(8, 128)], tags=["beam", "spin"])(lambda: cross(True))


def rotate90(cv):
    out = Canvas(cv.h, cv.w)
    for y in range(cv.h):
        for x in range(cv.w):
            out.px[x][cv.h - 1 - y] = cv.px[y][x]
    return out


model("attacks", "pillar_telegraph", 32, 128, "Предупреждение о колонне.", tags=["telegraph", "blink", "stretch-y"])(
    lambda: rotate90(telegraph_band(128, 32, 4, 27)))


@model("attacks", "pillar_active", 32, 128, "Сплошная колонна-стена. Тянется по высоте.", harmful=True,
       hitbox=[hb_rect(22, 128)], tags=["stretch-y"])
def _pillar():
    cv = Canvas(32, 128)
    cv.fill(T_rect(5, 0, 22, 128), HZ)
    cv.fill(lambda x, y: 6 < x < 26 and ((x + y) // 5) % 3 == 0, HOT, density=0.6)
    cv.vline(5, 0, 127, CORE)
    cv.vline(26, 0, 127, HZ2)
    cv.fill(T_union(T_rect(2, 0, 3, 128), T_rect(27, 0, 3, 128)), HZ, density=lambda x, y: 0.45 if 3 < x < 29 else 0.2)
    return cv


@model("attacks", "wall_block", 32, 32, "Блок-стена: из таких собирают коридоры и лабиринты.", harmful=True,
       hitbox=[hb_rect(28, 28)], tags=["block"])
def _wall_block():
    cv = Canvas(32, 32)
    cv.shade(T_rect(2, 2, 28, 28), HZ, HOT, HZ2)
    cv.fill(T_rect(7, 7, 18, 18), HZ2)
    cv.fill(T_rect(8, 8, 16, 16), HZ, density=0.3)
    cv.pixels([(4, 4), (27, 4), (4, 27), (27, 27)], CORE)
    return cv.outline(HZD)


@model("attacks", "falling_block_telegraph", 32, 32, "Предупреждение: сюда упадёт блок.", tags=["telegraph", "blink"])
def _falling_tel():
    cv = Canvas(32, 32)
    cv.fill(T_rect(3, 3, 26, 26), HZD, density=0.25)
    for x0, y0, x1, y1 in [(2, 2, 29, 2), (2, 29, 29, 29)]:
        cv.hline(x0, x1, y0, HZ, dash=(4, 3))
    for x in (2, 29):
        cv.vline(x, 2, 29, HZ, dash=(4, 3))
    cv.fill(T_polyline([(10, 9), (16, 15), (22, 9)], 3), HZ)
    cv.fill(T_polyline([(10, 17), (16, 23), (22, 17)], 3), HZ2)
    return cv


@model("attacks", "falling_block", 32, 32, "Падающий ящик с крестовиной.", harmful=True, hitbox=[hb_rect(28, 28)],
       tags=["block"])
def _falling_block():
    cv = Canvas(32, 32)
    cv.shade(T_rect(2, 2, 28, 28), HZ, HOT, HZ2)
    cv.fill(T_union(T_line(6, 6, 26, 26, 3), T_line(26, 6, 6, 26, 3)), HZ2)
    cv.fill(T_circle(16, 16, 2.5), HOT)
    return cv.outline(HZD)


@model("attacks", "spike_single", 16, 16, "Шип остриём вверх.", harmful=True,
       hitbox=[hb_poly([(8, 1), (15, 15), (1, 15)])], tags=["spike"])
def _spike():
    cv = Canvas(16, 16)
    cv.shade(T_poly([(8, 1), (15, 15), (1, 15)]), HZ, HOT, HZ2)
    return cv.outline(HZD)


@model("attacks", "spike_row", 128, 16, "Ряд шипов: пол или потолок арены.", harmful=True,
       hitbox=[hb_rect(128, 13, 64, 9.5)], tags=["spike", "stretch-x"])
def _spike_row():
    cv = Canvas(128, 16)
    tests = [T_poly([(i * 16 + 1, 14), (i * 16 + 8, 2), (i * 16 + 15, 14)]) for i in range(8)]
    cv.shade(T_union(*tests), HZ, HOT, HZ2)
    cv.fill(T_rect(0, 14, 128, 2), HZ2)
    cv.outline(HZD)
    return cv


@model("attacks", "spike_ball", 32, 32, "Шипастый шар.", harmful=True, hitbox=[hb_circle(10)], tags=["spin"])
def _spike_ball():
    cv = Canvas(32, 32)
    spikes = [T_poly([polar(16, 16, 8, a - 18), polar(16, 16, 15, a), polar(16, 16, 8, a + 18)]) for a in range(0, 360, 45)]
    cv.shade(T_union(T_circle(16, 16, 9), *spikes), HZ, HOT, HZ2)
    cv.fill(T_ring(16, 16, 6, 4.8), HOT)
    cv.fill(T_circle(16, 16, 2), CORE)
    return cv.outline(HZD)


@model("attacks", "saw_blade", 32, 32, "Циркулярная пила. Быстро вращается.", harmful=True, hitbox=[hb_circle(13)],
       tags=["spin"])
def _saw():
    cv = Canvas(32, 32)
    teeth = []
    for i in range(12):
        a0 = i * 30
        teeth += [polar(16, 16, 11, a0), polar(16, 16, 15.2, a0 + 20)]
    cv.shade(T_poly(teeth), HZ, HOT, HZ2)
    cv.fill(T_circle(16, 16, 9.5), HZ2)
    cv.fill(T_ring(16, 16, 7, 5.8), HOT)
    for i in range(4):
        x, y = polar(16, 16, 3.5, i * 90 + 45)
        cv.put(int(x), int(y), HZD)
    cv.fill(T_circle(16, 16, 1.6), CORE)
    return cv.outline(HZD)


@model("attacks", "shockwave_ring", 64, 64, "Ударная волна: кольцо расширяется от центра.", harmful=True,
       hitbox=[hb_ring(27.5, 4)], tags=["expand"])
def _shockwave():
    cv = Canvas(64, 64)
    cv.fill(T_ring(32, 32, 29.5, 25.5), HZ)
    cv.fill(T_ring(32, 32, 28.2, 26.8), CORE)
    cv.outline(HZD)
    cv.glow(32, 32, 30.5, 32, HZ, 0.4)
    return cv


@model("attacks", "shockwave_thin", 64, 64, "Тонкая ударная волна.", harmful=True, hitbox=[hb_ring(29.5, 2)],
       tags=["expand"])
def _shockwave_thin():
    cv = Canvas(64, 64)
    cv.fill(T_ring(32, 32, 30.4, 29), HOT)
    return cv.outline(HZD)


@model("attacks", "ring_gap", 64, 64, "Кольцо с проходом: проскочи в щель. Вращается.", harmful=True,
       hitbox=[hb_ring(27, 5, arc=(30, 330))], tags=["spin", "expand"])
def _ring_gap():
    cv = Canvas(64, 64)
    cv.shade(T_ring(32, 32, 29.5, 24.5, arc=(30, 330)), HZ, HOT, HZ2)
    cv.fill(T_ring(32, 32, 27.6, 26.6, arc=(36, 324)), CORE)
    return cv.outline(HZD)


@model("attacks", "pulse_telegraph", 64, 64, "Предупреждение о круговом взрыве.", tags=["telegraph", "blink"])
def _pulse_tel():
    cv = Canvas(64, 64)
    cv.fill(T_circle(32, 32, 27), HZD, density=0.22)
    cv.fill(lambda x, y: T_ring(32, 32, 28.6, 27.4)(x, y) and int((math.degrees(math.atan2(y - 32, x - 32)) + 360) / 12) % 2 == 0, HZ)
    cv.hline(28, 36, 32, HZ)
    cv.vline(32, 28, 36, HZ)
    return cv


@model("attacks", "pulse_active", 64, 64, "Круговой взрыв на месте предупреждения.", harmful=True,
       hitbox=[hb_circle(28)], tags=["pulse"])
def _pulse_act():
    cv = Canvas(64, 64)
    cv.fill(T_circle(32, 32, 28), HZ)
    cv.fill(T_circle(32, 32, 21), HOT, density=lambda x, y: 1.1 - math.hypot(x - 32, y - 32) / 21)
    cv.fill(T_circle(32, 32, 9), CORE, density=lambda x, y: 1.2 - math.hypot(x - 32, y - 32) / 9)
    cv.fill(T_ring(32, 32, 28, 26.8), CORE)
    cv.outline(HZD)
    cv.glow(32, 32, 29, 32, HZ, 0.45)
    return cv


def bomb_core(cv, cx, cy):
    cv.shade(T_circle(cx, cy, 7.6), HZ, HOT, HZ2)
    cv.fill(T_ring(cx, cy, 5.4, 4.2), HOT)
    for a in (45, 135, 225, 315):
        x, y = polar(cx, cy, 8.8, a)
        cv.put(int(x), int(y), HOT)
    cv.fill(T_circle(cx, cy, 1.8), CORE)
    return cv


@model("attacks", "bomb_core", 24, 24, "Бомба: пульсирует несколько тактов и взрывается пулями.", harmful=True,
       hitbox=[hb_circle(7.5)], tags=["pulse"])
def _bomb():
    cv = bomb_core(Canvas(24, 24), 12, 12).outline(HZD)
    cv.glow(12, 12, 9, 12, HZ, 0.4)
    return cv


@model("attacks", "bomb_armed", 32, 32, "Взведённая бомба с пунктиром радиуса взрыва.", harmful=True,
       hitbox=[hb_circle(7.5)], tags=["blink"])
def _bomb_armed():
    cv = bomb_core(Canvas(32, 32), 16, 16).outline(HZD)
    cv.fill(lambda x, y: T_ring(16, 16, 15, 14)(x, y) and int((math.degrees(math.atan2(y - 16, x - 16)) + 360) / 15) % 2 == 0, HZ)
    return cv


@model("attacks", "explosion_burst", 64, 64, "Вспышка взрыва (1–2 кадра после бомбы).", harmful=True,
       hitbox=[hb_circle(24)], tags=["expand"])
def _explosion():
    cv = Canvas(64, 64)
    cv.fill(T_poly(star(32, 32, 30, 17, 12)), HOT)
    cv.fill(T_poly(star(32, 32, 18, 11, 12, rot=-75)), CORE)
    cv.fill(T_circle(32, 32, 7), ML)
    cv.outline(HZ)
    return cv


_SHRAP = [polar(32, 32, 25, i * 30) for i in range(12)]


@model("attacks", "shrapnel_ring", 64, 64, "Кольцо осколков, разлетающихся от центра.", harmful=True,
       hitbox=[hb_circle(3, x, y) for x, y in _SHRAP], tags=["expand", "pattern"])
def _shrapnel():
    cv = Canvas(64, 64)
    for i in range(12):
        a = i * 30
        cv.fill(T_poly([polar(32, 32, 21, a - 8), polar(32, 32, 30, a), polar(32, 32, 21, a + 8)]), HZ)
    cv.outline(HZD)
    cv.fill(T_ring(32, 32, 10, 8.8), HOT)
    cv.fill(T_poly(star(32, 32, 5.5, 1.5, 4, rot=-45)), CORE)
    return cv


@model("attacks", "rotating_bar", 128, 16, "Вращающаяся балка с осью в центре.", harmful=True,
       hitbox=[hb_rect(124, 8)], tags=["spin", "stretch-x"])
def _bar():
    cv = Canvas(128, 16)
    cv.shade(T_union(T_rect(4, 4, 120, 8), T_circle(4, 8, 4), T_circle(124, 8, 4)), HZ, HOT, HZ2)
    cv.hline(6, 121, 7, CORE)
    cv.shade(T_circle(64, 8, 5.2), HZ2, HZ, HZD)
    cv.fill(T_circle(64, 8, 1.8), CORE)
    return cv.outline(HZD)


@model("attacks", "spinner_cross", 64, 64, "Крестовина из двух балок: вращается в центре арены.", harmful=True,
       hitbox=[hb_rect(60, 8), hb_rect(8, 60)], tags=["spin"])
def _spinner_cross():
    cv = Canvas(64, 64)
    cv.shade(T_union(T_rect(2, 28, 60, 8), T_rect(28, 2, 8, 60)), HZ, HOT, HZ2)
    cv.hline(5, 58, 31, CORE)
    cv.vline(31, 5, 58, CORE)
    cv.shade(T_circle(32, 32, 7), HZ2, HZ, HZD)
    cv.fill(T_circle(32, 32, 2.2), CORE)
    return cv.outline(HZD)


_TRI = [rotate_points([(32, 28), (61, 28), (61, 36), (32, 36)], 32, 32, a) for a in (0, 120, 240)]


@model("attacks", "spinner_tri", 64, 64, "Трёхлопастная вертушка.", harmful=True,
       hitbox=[hb_rect(29, 8, 32 + 14.5 * math.cos(math.radians(a)), 32 + 14.5 * math.sin(math.radians(a)), angle=a)
               for a in (0, 120, 240)], tags=["spin"])
def _spinner_tri():
    cv = Canvas(64, 64)
    cv.shade(T_union(*[T_poly(p) for p in _TRI]), HZ, HOT, HZ2)
    cv.fill(T_union(*[T_line(*polar(32, 32, 8, a), *polar(32, 32, 27, a), 1.2) for a in (0, 120, 240)]), CORE)
    cv.shade(T_circle(32, 32, 7), HZ2, HZ, HZD)
    cv.fill(T_circle(32, 32, 2.2), CORE)
    return cv.outline(HZD)


@model("attacks", "homing_missile", 24, 12, "Самонаводящаяся ракета.", harmful=True, hitbox=[hb_rect(15, 5, 15, 6)],
       tags=["directional"])
def _missile():
    return Canvas(24, 12).ascii([
        "........................",
        "....ooo.................",
        "....orro................",
        "h...oorroooooooo........",
        "hh..oorrrrrrrrrrroo.....",
        "hhhhorrhhhhhhhhCrrro....",
        "hhhhorrhhhhhhhhCCrrro...",
        "hh..oorrrrrrrrrrrooo....",
        "h...oorroooooooo........",
        "....orro................",
        "....ooo.................",
        "........................",
    ], {"o": HZD, "r": HZ, "h": HOT, "C": CORE})


_WAVE = [(x, 16 + 8 * math.sin(2 * math.pi * x / 64)) for x in range(0, 129, 2)]


@model("attacks", "wave_band", 128, 32, "Волна-лента, ползёт по экрану.", harmful=True,
       hitbox=[hb_polyline(_WAVE[::4], 5)], tags=["beam", "stretch-x"])
def _wave():
    cv = Canvas(128, 32)
    cv.fill(T_polyline(_WAVE, 5.5), HZ)
    cv.fill(T_polyline(_WAVE, 1.4), CORE)
    cv.outline(HZD)
    cv.fill(T_polyline(_WAVE, 11), HZ, density=0.3, under=True)
    return cv


_ZIG = [(i * 8, 5 if i % 2 == 0 else 19) for i in range(17)]


@model("attacks", "zigzag_beam", 128, 24, "Зигзаг-молния.", harmful=True, hitbox=[hb_polyline(_ZIG, 3)],
       tags=["beam", "flicker", "stretch-x"])
def _zigzag():
    cv = Canvas(128, 24)
    cv.fill(T_polyline(_ZIG, 3.2), HZ)
    cv.fill(T_polyline(_ZIG, 1.0), CORE)
    return cv.outline(HZD)


_SPIRAL = []
for _arm in range(3):
    for _j in range(8):
        _t = _j / 7
        _x, _y = polar(32, 32, 5 + _t * 24, _arm * 120 + _t * 200)
        _SPIRAL.append((_x, _y, 1.2 + _t * 1.6))


@model("attacks", "spiral_arms", 64, 64, "Трёхрукавная спираль из пуль (вращающийся узор).", harmful=True,
       hitbox=[hb_circle(round(r, 1), x, y) for x, y, r in _SPIRAL], tags=["spin", "pattern"])
def _spiral():
    cv = Canvas(64, 64)
    for x, y, r in _SPIRAL:
        cv.fill(T_circle(x, y, r), HZ)
        cv.put(int(x), int(y), CORE)
    return cv.outline(HZD)


_RING = [polar(32, 32, 25, i * 22.5) for i in range(16)]


@model("attacks", "bullet_ring", 64, 64, "Кольцо из 16 пуль — залп во все стороны.", harmful=True,
       hitbox=[hb_circle(2, x, y) for x, y in _RING], tags=["expand", "pattern"])
def _bullet_ring():
    cv = Canvas(64, 64)
    for x, y in _RING:
        cv.fill(T_circle(x, y, 2.2), HZ)
        cv.put(int(x), int(y), CORE)
    return cv.outline(HZD)


_FAN = [(polar(6, 32, 28, a), a) for a in range(-36, 37, 18)] + [(polar(6, 32, 48, a), a) for a in range(-36, 37, 12)]


@model("attacks", "bullet_fan", 64, 64, "Веер пуль из точки слева (точка привязки — источник залпа).", harmful=True,
       hitbox=[hb_circle(2, p[0], p[1]) for p, _ in _FAN], tags=["pattern"], anchor=(6 / 64, 0.5))
def _bullet_fan():
    cv = Canvas(64, 64)
    for (x, y), a in _FAN:
        cv.fill(T_poly(regular(x, y, 3.2, 3, rot=a)), HZ)
    cv.outline(HZD)
    cv.fill(T_circle(6, 32, 2.5), HOT)
    return cv


def wedge_test(cx, cy, r, a0, a1):
    def t(x, y):
        d = math.hypot(x - cx, y - cy)
        if d > r or d < 0.5:
            return False
        a = math.degrees(math.atan2(y - cy, x - cx))
        return a0 <= a <= a1
    return t


@model("attacks", "cone_telegraph", 128, 128, "Предупреждение о конусе 60°. Привязка — вершина слева.",
       tags=["telegraph", "blink"], anchor=(0, 0.5))
def _cone_tel():
    cv = Canvas(128, 128)
    cv.fill(wedge_test(0, 64, 125, -30, 30), HZD, density=0.22)
    for a in (-30, 30):
        for i in range(0, 125):
            if i % 10 < 6:
                x, y = polar(0, 64, i, a)
                cv.put(int(x), int(y), HZ)
    cv.fill(lambda x, y: T_ring(0, 64, 125, 123.8)(x, y) and abs(math.degrees(math.atan2(y - 64, x))) <= 30 and int(y) % 8 < 5, HZ)
    return cv


@model("attacks", "cone_active", 128, 128, "Конусный удар-выдох на 60°. Привязка — вершина слева.", harmful=True,
       hitbox=[hb_sector(125, -30, 30, 0, 64)], tags=["beam", "flicker"], anchor=(0, 0.5))
def _cone_act():
    cv = Canvas(128, 128)
    w = wedge_test(0, 64, 125, -30, 30)
    cv.fill(w, HZ2)
    cv.fill(w, HZ, density=lambda x, y: 1.25 - math.hypot(x, y - 64) / 125)
    cv.fill(w, HOT, density=lambda x, y: 1.0 - math.hypot(x, y - 64) / 70)
    cv.fill(w, CORE, density=lambda x, y: 1.0 - math.hypot(x, y - 64) / 30)
    return cv.outline(HZD)


@model("attacks", "grid_cell_telegraph", 16, 16, "Клетка пола перед ударом (атаки по сетке).",
       tags=["telegraph", "blink"])
def _grid_tel():
    cv = Canvas(16, 16)
    cv.fill(T_rect(1, 1, 14, 14), HZD, density=0.25)
    for y in (0, 15):
        cv.hline(0, 15, y, HZ, dash=(3, 2))
    for x in (0, 15):
        cv.vline(x, 0, 15, HZ, dash=(3, 2))
    return cv


@model("attacks", "grid_cell_active", 16, 16, "Клетка пола, которая бьёт. Ставится вплотную к соседним.",
       harmful=True, hitbox=[hb_rect(16, 16)], tags=["pulse"])
def _grid_act():
    cv = Canvas(16, 16)
    cv.fill(T_rect(0, 0, 16, 16), HZD)
    cv.shade(T_rect(1, 1, 14, 14), HZ, HOT, HZ2)
    cv.fill(T_rect(5, 5, 6, 6), HOT)
    cv.fill(T_rect(7, 7, 2, 2), CORE)
    return cv


@model("attacks", "beat_square", 32, 32, "Квадрат, который пульсирует строго в такт.", harmful=True,
       hitbox=[hb_rect(28, 28)], tags=["pulse"])
def _beat_square():
    cv = Canvas(32, 32)
    cv.fill(T_diff(T_rect(2, 2, 28, 28), T_rect(4, 4, 24, 24)), HZ)
    cv.shade(T_rect(8, 8, 16, 16), HZ, HOT, HZ2)
    cv.fill(T_rect(12, 12, 8, 8), HOT)
    cv.fill(T_rect(14, 14, 4, 4), CORE)
    return cv.outline(HZD)


@model("attacks", "crusher", 64, 32, "Пресс с зубьями: опускается сверху и давит.", harmful=True,
       hitbox=[hb_rect(62, 30)], tags=["block"])
def _crusher():
    cv = Canvas(64, 32)
    teeth = [T_poly([(i * 8, 21), (i * 8 + 4, 31), (i * 8 + 8, 21)]) for i in range(8)]
    cv.shade(T_union(T_rect(1, 1, 62, 21), *teeth), HZ, HOT, HZ2)
    cv.fill(lambda x, y: 3 < x < 61 and 3 < y < 19 and ((x + y) // 4) % 3 == 0, HZ2)
    return cv.outline(HZD)


@model("attacks", "shuriken", 24, 24, "Сюрикен-вертушка.", harmful=True, hitbox=[hb_circle(7)], tags=["spin"])
def _shuriken():
    cv = Canvas(24, 24)
    pts = []
    for a in (0, 90, 180, 270):
        pts += [polar(12, 12, 11.5, a - 90), polar(12, 12, 7, a - 90 + 25), polar(12, 12, 4.2, a - 90 + 60)]
    cv.shade(T_poly(pts), HZ, HOT, HZ2)
    cv.fill(T_circle(12, 12, 2.2), HZD)
    cv.put(11, 11, CORE)
    return cv.outline(HZD)


_ORBIT = [polar(32, 32, 24, i * 45) for i in range(8)]


@model("attacks", "orbit_shards", 64, 64, "Восемь осколков на орбите вокруг босса или игрока.", harmful=True,
       hitbox=[hb_circle(2.5, x, y) for x, y in _ORBIT], tags=["spin", "pattern"])
def _orbit():
    cv = Canvas(64, 64)
    for i, (x, y) in enumerate(_ORBIT):
        a = i * 45 + 90
        cv.fill(T_poly(rotate_points([(x + 4, y), (x - 2.5, y - 2.2), (x - 1, y), (x - 2.5, y + 2.2)], x, y, a)), HZ)
    cv.outline(HZD)
    cv.fill(T_ring(32, 32, 24.5, 23.5), HZ2, density=0.3, under=True)
    return cv


@model("attacks", "warning_sign", 32, 32, "Знак «!» перед опасной атакой.", tags=["telegraph", "blink"])
def _warning_sign():
    cv = Canvas(32, 32)
    cv.fill(T_diff(T_poly([(16, 2), (30, 28), (2, 28)]), T_poly([(16, 8.5), (25, 25), (7, 25)])), HZ)
    cv.fill(T_poly([(16, 8.5), (25, 25), (7, 25)]), HZD, density=0.35)
    cv.fill(T_union(T_rect(15, 12, 2, 7), T_rect(15, 21, 2, 2)), CORE)
    return cv.outline(HZD)


@model("attacks", "warning_arrow", 32, 32, "Стрелка у края экрана: оттуда прилетит атака.",
       tags=["telegraph", "blink", "directional"])
def _warning_arrow():
    cv = Canvas(32, 32)
    cv.fill(T_polyline([(17, 6), (27, 16), (17, 26)], 4.2), HZ)
    cv.fill(T_polyline([(7, 6), (17, 16), (7, 26)], 4.2), HZ2)
    return cv.outline(HZD)


@model("attacks", "snake_head", 16, 16, "Голова змейки: за ней тянется цепочка сегментов.", harmful=True,
       hitbox=[hb_circle(6)], tags=["directional"])
def _snake_head():
    cv = Canvas(16, 16)
    cv.shade(T_poly([(15, 8), (10, 2), (1.5, 3), (1.5, 13), (10, 14)]), HZ, HOT, HZ2)
    cv.pixels([(9, 5), (9, 10)], CORE)
    return cv.outline(HZD)


@model("attacks", "snake_segment", 12, 12, "Сегмент тела змейки.", harmful=True, hitbox=[hb_circle(4.5)],
       tags=["chain"])
def _snake_seg():
    cv = Canvas(12, 12)
    cv.shade(T_circle(6, 6, 4.6), HZ, HOT, HZ2)
    cv.fill(T_circle(6, 6, 1.6), HZ2)
    return cv.outline(HZD)


@model("attacks", "snake_tail", 12, 12, "Хвост змейки (смотрит назад, влево).", harmful=True, hitbox=[hb_circle(3)],
       tags=["chain"])
def _snake_tail():
    cv = Canvas(12, 12)
    cv.shade(T_poly([(10.5, 2.5), (10.5, 9.5), (1, 6)]), HZ, HOT, HZ2)
    return cv.outline(HZD)


# --- тематические атаки «Lost Way Home» ---

CAR_MAP = {"o": HZD, "r": HZ, "h": HOT, "d": HZ2, "C": CORE, "k": O, "g": INKL, "w": MS, "s": ML}


@model("attacks", "car", 48, 20, "Машина на дороге: проносится через экран в тумане. Едет вправо.", harmful=True,
       hitbox=[hb_rect(44, 12, 24, 11)], tags=["directional"])
def _car():
    return Canvas(48, 20).ascii([
        "................................................",
        "................................................",
        "..............oooooooooooooooo..................",
        ".............orrrrrrrrrrrrrrrro.................",
        "............orrgggggggrgggggggro................",
        "...........orrgsggggggrggggggggro...............",
        "..........orrrggggggggrgggggggggro..............",
        "....ooooooorrrrrrrrrrrrrrrrrrrrrrrooooooo.......",
        "...orrhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhro.....",
        "..orrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrCo....",
        "..orrrrrrrrrrrrrrrrrdrrrrrrrrrrrrrrrrrrrrrCCo...",
        "..odrrrrrrrrrrrrrrrrdrrrrrrrrrrrrrrrrrrrrrrro...",
        "..oddrrrrrrrrrrrrrrrdrrrrrrrrrrrrrrrrrrrrrrdo...",
        "..oddddkkkkkddddddddddddddddddddkkkkkddddddo....",
        "...ooookgggkooooooooooooooooooookgggkoooooo.....",
        "......kgwwwgk..................kgwwwgk..........",
        "......kgwswgk..................kgwswgk..........",
        "......kgwwwgk..................kgwwwgk..........",
        ".......kgggk....................kgggk...........",
        "........kkk......................kkk............",
    ], CAR_MAP)


def headlights(active):
    cv = Canvas(128, 48)
    beams = [wedge_test(0, 16, 128, -6, 12), wedge_test(0, 32, 128, -12, 6)]
    if active:
        for b in beams:
            cv.fill(b, HOT, density=lambda x, y: 0.95 - x / 150)
            cv.fill(b, CORE, density=lambda x, y: 0.9 - x / 70)
    else:
        for b in beams:
            cv.fill(b, HZD, density=0.2)
        for oy, angs in ((16, (-6, 12)), (32, (-12, 6))):
            for a in angs:
                for i in range(0, 128):
                    if i % 8 < 5:
                        x, y = polar(0, oy, i, a)
                        cv.put(int(x), int(y), HZ)
    return cv


model("attacks", "headlights_telegraph", 128, 48, "Предупреждение: сейчас из тумана ударят фары. Привязка — слева.",
      tags=["telegraph", "blink"], anchor=(0, 0.5))(lambda: headlights(False))
model("attacks", "headlights_active", 128, 48, "Слепящий свет фар: два луча из тумана. Привязка — слева.",
      harmful=True, hitbox=[hb_sector(128, -6, 12, 0, 16), hb_sector(128, -12, 6, 0, 32)], tags=["beam", "flicker"],
      anchor=(0, 0.5))(lambda: headlights(True))


@model("attacks", "falling_lamp", 32, 8, "Сорвавшаяся лампа дневного света: падает с потолка коридора.",
       harmful=True, hitbox=[hb_rect(30, 6)], tags=["block"])
def _falling_lamp():
    cv = Canvas(32, 8)
    cv.fill(T_rect(1, 1, 30, 3), HZ2)
    cv.fill(T_rect(2, 4, 28, 3), CORE)
    cv.hline(2, 29, 4, ML)
    cv.fill(T_rect(1, 3, 2, 4), HZ)
    cv.fill(T_rect(29, 3, 2, 4), HZ)
    return cv.outline(HZD)


@model("attacks", "locker_slam", 16, 40, "Дверца шкафчика, которая захлопывается на игроке.", harmful=True,
       hitbox=[hb_rect(14, 38)], tags=["block"])
def _locker_slam():
    cv = Canvas(16, 40)
    cv.shade(T_rect(1, 1, 14, 38), HZ, HOT, HZ2)
    for y in range(5, 13, 2):
        cv.hline(4, 11, y, HZ2)
    cv.fill(T_rect(11, 19, 2, 4), CORE)
    cv.fill(T_rect(6, 30, 4, 2), HZ2)
    return cv.outline(HZD)


def road_crack(active):
    cv = Canvas(64, 16)
    rng = random.Random(3)
    pts = [(0, 8)]
    x = 0
    while x < 64:
        x += rng.randint(4, 7)
        pts.append((min(64, x), 8 + rng.uniform(-4.5, 4.5)))
    if active:
        cv.fill(T_polyline(pts, 3.2), HZ)
        cv.fill(T_polyline(pts, 1.1), CORE)
        cv.outline(HZD)
        cv.fill(T_polyline(pts, 8), HOT, density=0.18, under=True)
    else:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            cv.bline(int(x0), int(y0), int(x1), int(y1), HZ)
        cv.fill(T_polyline(pts, 6), HZD, density=0.25, under=True)
    return cv, pts


model("attacks", "road_crack_telegraph", 64, 16, "Трещина в асфальте перед прорывом.",
      tags=["telegraph", "blink", "stretch-x"])(lambda: road_crack(False)[0])
model("attacks", "road_crack_active", 64, 16, "Трещина раскрылась: из неё бьёт огонь.", harmful=True,
      hitbox=[hb_polyline(road_crack(True)[1], 3)], tags=["beam", "flicker", "stretch-x"])(lambda: road_crack(True)[0])


@model("attacks", "sign_no_entry", 24, 24, "Сорванный знак «въезд запрещён»: крутится и летит.", harmful=True,
       hitbox=[hb_circle(10)], tags=["spin"])
def _sign():
    cv = Canvas(24, 24)
    cv.shade(T_circle(12, 12, 10.4), HZ, HOT, HZ2)
    cv.fill(T_ring(12, 12, 10.4, 9.2), ML)
    cv.fill(T_rect(6, 10, 12, 4), ML)
    return cv.outline(HZD)


@model("attacks", "traffic_cone", 12, 16, "Дорожный конус-препятствие.", harmful=True,
       hitbox=[hb_poly([(6, 1), (11, 15), (1, 15)])], tags=["block"])
def _cone():
    cv = Canvas(12, 16)
    cv.shade(T_union(T_poly([(6, 0.5), (10, 13), (2, 13)]), T_rect(0.5, 13, 11, 2.5)), HOT, CORE, HZ)
    cv.fill(T_union(T_rect(3, 5, 6, 2), T_rect(2, 9, 8, 2)), ML)
    return cv.outline(HZD)


# ===========================================================================
# БОССЫ
# ===========================================================================


@model("bosses", "boss_core_hex", 64, 64, "Ядро босса из вложенных шестиугольников.", harmful=True,
       hitbox=[hb_circle(24)], tags=["pulse", "spin"])
def _boss_hex():
    cv = Canvas(64, 64)
    cv.shade(T_poly(regular(32, 32, 28, 6)), HZ2, HZ, HZD)
    cv.shade(T_poly(regular(32, 32, 20, 6)), HZ, HOT, HZ2)
    cv.fill(T_poly(regular(32, 32, 12, 6, rot=0)), HOT)
    cv.fill(T_circle(32, 32, 5.5), CORE)
    cv.outline(HZD)
    cv.glow(32, 32, 28, 32, HZ, 0.4)
    return cv


@model("bosses", "boss_core_rings", 64, 64, "Ядро в кольцах с разрывами. Кольца вращай в разные стороны.",
       harmful=True, hitbox=[hb_circle(13), hb_ring(27, 4)], tags=["spin"])
def _boss_rings():
    cv = Canvas(64, 64)
    for i in range(4):
        cv.fill(T_ring(32, 32, 29.5, 25.5, arc=(i * 90 + 10, i * 90 + 80)), HZ)
    for i in range(3):
        cv.fill(T_ring(32, 32, 22.5, 19, arc=(i * 120 + 40, i * 120 + 140)), HZ2)
    cv.shade(T_circle(32, 32, 13), HZ, HOT, HZ2)
    cv.fill(T_ring(32, 32, 9.5, 8.3), HZ2)
    cv.fill(T_circle(32, 32, 4), CORE)
    return cv.outline(HZD)


@model("bosses", "boss_shell_arc", 64, 64, "Сегмент брони (90°): четыре копии с поворотом — оболочка вокруг ядра.",
       harmful=True, hitbox=[hb_ring(26.5, 8, arc=(-45, 45))], tags=["spin"])
def _boss_shell():
    cv = Canvas(64, 64)
    cv.shade(T_ring(32, 32, 30.5, 22.5, arc=(-45, 45)), HZ, HOT, HZ2)
    cv.fill(T_ring(32, 32, 27, 26, arc=(-38, 38)), HZ2)
    for a in (-30, 0, 30):
        x, y = polar(32, 32, 26.5, a)
        cv.put(int(x), int(y), CORE)
    return cv.outline(HZD)


@model("bosses", "boss_crown", 64, 32, "Корона из шипов — сверху на ядре босса.", harmful=True,
       hitbox=[hb_rect(56, 27, 32, 15)], tags=["spike"])
def _boss_crown():
    cv = Canvas(64, 32)
    spikes = [T_poly([(x - 5, 22), (x, tip), (x + 5, 22)]) for x, tip in zip((10, 21, 32, 43, 54), (8, 4, 1, 4, 8))]
    cv.shade(T_union(*spikes, T_poly([(4, 29), (60, 29), (57, 21), (7, 21)])), HZ, HOT, HZ2)
    for i, x in enumerate((15, 24, 32, 40, 49)):
        cv.put(x, 25, CORE if i == 2 else HOT)
        cv.put(x, 24, CORE if i == 2 else HOT)
    return cv.outline(HZD)


_ARM = [(6, 3), (75, 6), (95, 8), (75, 10), (6, 13)]


@model("bosses", "boss_arm", 96, 16, "Рука-клинок босса. Привязка — сустав слева.", harmful=True,
       hitbox=[hb_poly(_ARM)], tags=["spin"], anchor=(6 / 96, 0.5))
def _boss_arm():
    cv = Canvas(96, 16)
    cv.shade(T_poly(_ARM), HZ, HOT, HZ2)
    cv.hline(12, 84, 8, CORE)
    cv.shade(T_circle(38, 8, 2.6), HZ2, HZ, HZD)
    cv.shade(T_circle(6, 8, 6), HZ2, HZ, HZD)
    cv.fill(T_circle(6, 8, 2), CORE)
    return cv.outline(HZD)


_LUNAR_ORBS = [polar(32, 32, 29, a) for a in (-60, -30, 0, 30, 60)]


@model("bosses", "boss_lunar", 64, 64, "Лунный босс: огромный огненный серп со свитой из пуль.", harmful=True,
       hitbox=[hb_circle(11, 16, 32)] + [hb_circle(2, x, y) for x, y in _LUNAR_ORBS], tags=["pulse"])
def _boss_lunar():
    cv = Canvas(64, 64)
    crescent = T_diff(T_circle(30, 32, 25), T_circle(42, 32, 21))
    cv.shade(crescent, HZ, HOT, HZ2)
    cv.shade(T_circle(15, 32, 4.2), HZ2, HZ, HZD)
    cv.fill(T_circle(15, 32, 1.6), CORE)
    for x, y in _LUNAR_ORBS:
        cv.fill(T_circle(x, y, 2.2), HZ)
        cv.put(int(x), int(y), CORE)
    cv.outline(HZD)
    cv.glow(30, 32, 25, 30, HZ, 0.35, arc=(100, 260))
    return cv


@model("bosses", "boss_minion_diamond", 16, 16, "Приспешник-ромб.", harmful=True, hitbox=[hb_circle(6)],
       tags=["spin"])
def _minion_diamond():
    cv = Canvas(16, 16)
    cv.shade(lambda x, y: abs(x - 8) + abs(y - 8) <= 7, HZ, HOT, HZ2)
    cv.fill(lambda x, y: abs(x - 8) + abs(y - 8) <= 3, HZ2)
    cv.fill(T_rect(7, 7, 2, 2), CORE)
    return cv.outline(HZD)


@model("bosses", "boss_minion_tri", 16, 16, "Приспешник-треугольник, летит остриём вперёд.", harmful=True,
       hitbox=[hb_circle(5)], tags=["directional"])
def _minion_tri():
    cv = Canvas(16, 16)
    cv.shade(T_poly([(15, 8), (2, 1.5), (5, 8), (2, 14.5)]), HZ, HOT, HZ2)
    cv.fill(T_rect(8, 7, 2, 2), CORE)
    return cv.outline(HZD)


@model("bosses", "boss_minion_square", 16, 16, "Приспешник-квадрат с крестом.", harmful=True, hitbox=[hb_rect(12, 12)],
       tags=["spin"])
def _minion_square():
    cv = Canvas(16, 16)
    cv.shade(T_rect(2, 2, 12, 12), HZ, HOT, HZ2)
    cv.fill(T_union(T_line(4.5, 4.5, 11.5, 11.5, 1.6), T_line(11.5, 4.5, 4.5, 11.5, 1.6)), HZ2)
    cv.fill(T_rect(7, 7, 2, 2), CORE)
    return cv.outline(HZD)


SHADOW_MAP = {"o": HZD, "k": O, "i": INK, "e": HZ, "E": CORE}


@model("bosses", "shadow_walker", 16, 32, "Тень-преследователь: идёт за игроком, глаза светятся красным.",
       harmful=True, hitbox=[hb_rect(10, 28, 8, 17)], tags=["chase"], anchor=(0.5, 1.0))
def _shadow_walker():
    return Canvas(16, 32).ascii([
        "................",
        "......oooo......",
        ".....okkkko.....",
        "....okkkkkko....",
        "....okEkkEko....",
        "....okekkeko....",
        "....okkkkkko....",
        ".....okkkko.....",
        "....okkkkkko....",
        "...okkkkkkkko...",
        "..okkkikkikkko..",
        "..okkkikkikkko..",
        "..okkkikkikkko..",
        "..okkokkkkokko..",
        "..okkokkkkokko..",
        "..okkokkkkokko..",
        "..oko.okkko.oko.",
        "..oko.okkko.oko.",
        "...o..okkko..o..",
        "......okkko.....",
        ".....okkkkko....",
        ".....okkokko....",
        ".....okkokko....",
        ".....okkokko....",
        ".....okkokko....",
        ".....okkokko....",
        "....okkko.okko..",
        "....okko..okko..",
        "....okko..okko..",
        "...okkko..okkko.",
        "...okkko..okkko.",
        "...ooooo..ooooo.",
    ], SHADOW_MAP)


@model("bosses", "boss_shadow", 48, 64, "Большая тень: босс тумана с горящими глазами и рваным низом.",
       harmful=True, hitbox=[hb_rect(36, 52, 24, 30)], tags=["pulse"], anchor=(0.5, 1.0))
def _boss_shadow():
    cv = Canvas(48, 64)
    body = T_union(T_ellipse(24, 16, 12, 13), T_poly([(8, 26), (40, 26), (46, 60), (2, 60)]))
    cv.fill(body, O)
    cv.fill(T_inter(body, lambda x, y: y > 48), INK, density=lambda x, y: (y - 48) / 14)
    for ex in (18, 30):
        cv.fill(T_ellipse(ex, 15, 2.6, 1.6), HZ)
        cv.put(ex, 15, CORE)
        cv.put(ex - 1, 15, CORE)
    cv.fill(T_rect(19, 22, 10, 1), HZ2)
    rng = random.Random(5)
    for x in range(2, 47, 3):
        h = rng.randint(1, 4)
        cv.erase(T_rect(x, 64 - h, 2, h))
    cv.outline(HZD)
    cv.fill(T_ellipse(24, 30, 26, 32), HZD, density=0.18, under=True)
    return cv


@model("bosses", "boss_streetlight", 32, 96, "Фонарь-босс: голова горит красным глазом и стреляет светом.",
       harmful=True, hitbox=[hb_circle(9, 16, 12)], tags=["pulse"], anchor=(0.5, 1.0))
def _boss_streetlight():
    cv = Canvas(32, 96)
    cv.fill(T_rect(14, 20, 4, 72), INK)
    cv.fill(T_rect(15, 20, 1, 72), INKL)
    cv.fill(T_rect(10, 90, 12, 6), INK)
    cv.fill(T_poly([(4, 10), (28, 10), (24, 4), (8, 4)]), INK)
    cv.shade(T_ellipse(16, 14, 9, 5), HZ, HOT, HZ2)
    cv.fill(T_ellipse(16, 14, 4, 2.6), CORE)
    cv.fill(T_rect(15, 13, 2, 2), ML)
    cv.outline(HZD)
    cv.glow(16, 14, 9, 16, HZ, 0.4)
    return cv


@model("bosses", "boss_exit_sign", 64, 32, "Табличка «выход», сошедшая с ума: убегает и стреляет стрелками.",
       harmful=True, hitbox=[hb_rect(58, 26)], tags=["flicker"])
def _boss_exit():
    cv = Canvas(64, 32)
    cv.shade(T_rect(3, 3, 58, 26), HZ, HOT, HZ2)
    cv.fill(T_rect(6, 6, 52, 20), HZ2)
    cv.fill(T_union(T_poly([(10, 16), (22, 9), (22, 13), (34, 13), (34, 19), (22, 19), (22, 23)])), CORE)
    cv.fill(T_rect(40, 9, 14, 14), CORE)
    cv.fill(T_rect(42, 11, 10, 12), HZ2)
    cv.fill(T_rect(49, 16, 1, 2), CORE)
    rng = random.Random(9)
    for _ in range(26):
        x, y = rng.randint(4, 59), rng.randint(4, 27)
        cv.put(x, y, rng.choice([HZ, HOT, HZD]))
    return cv.outline(HZD)


# ===========================================================================
# ИГРОК
# ===========================================================================


def player_shape(shape, cx=6, cy=6, s=4.2):
    if shape == "square":
        return T_rect(cx - s, cy - s, 2 * s, 2 * s)
    if shape == "circle":
        return T_circle(cx, cy, s + 0.3)
    if shape == "triangle":
        return T_poly([(cx + s + 0.8, cy), (cx - s, cy - s - 0.3), (cx - s, cy + s + 0.3)])
    if shape == "diamond":
        return lambda x, y: abs(x - cx) + abs(y - cy) <= s + 0.9
    if shape == "hex":
        return T_poly(regular(cx, cy, s + 0.6, 6, rot=0))
    raise ValueError(shape)


def player_model(shape, base=PLC, light=PLL, shade=PLS, dark=PLD):
    cv = Canvas(12, 12)
    cv.shade(player_shape(shape), base, light, shade)
    cv.fill(player_shape(shape, s=1.2), light)
    return cv.outline(dark)


WISP_MAP = {"o": PLD, "s": PLS, "p": PLC, "l": PLL}


@model("player", "player_wisp", 12, 12, "Игрок-огонёк: маленький свет, который ищет дорогу домой. Основной вариант.",
       hitbox=[hb_circle(3, 6, 7)], tags=["player", "flicker"])
def _player_wisp():
    return Canvas(12, 12).ascii([
        ".....o......",
        "....opo.....",
        "....opo..o..",
        "...oppo.opo.",
        "..oppspoppo.",
        "..opplppppo.",
        ".opplllpppo.",
        ".opllllllpo.",
        ".opplllllpo.",
        ".osppllppso.",
        "..osspppso..",
        "...oooooo...",
    ], WISP_MAP)


@model("player", "player_lantern", 12, 14, "Игрок-фонарик: другой вариант главного героя.", hitbox=[hb_circle(3.5, 6, 8)],
       tags=["player", "flicker"])
def _player_lantern():
    return Canvas(12, 14).ascii([
        "....oooo....",
        "...o....o...",
        "...oooooo...",
        "..oiiiiiio..",
        "..oippppio..",
        "..oplllppo..",
        "..opllllpo..",
        "..opllllpo..",
        "..oppllppo..",
        "..oippppio..",
        "..oiiiiiio..",
        "...oooooo...",
        "....oiio....",
        ".....oo.....",
    ], {**WISP_MAP, "i": INKL})


PLAYER_NAMES = {"square": "квадрат", "circle": "круг", "triangle": "треугольник", "diamond": "ромб",
                "hex": "шестиугольник"}
for _shape, _ru in PLAYER_NAMES.items():
    model("player", f"player_{_shape}", 12, 12, f"Игрок-{_ru}.", hitbox=[hb_circle(3)],
          tags=["player"] + (["directional"] if _shape == "triangle" else []))(lambda s=_shape: player_model(s))

for _c, _ru in [("violet", "фиолетовый"), ("blue", "синий"), ("mint", "мятный")]:
    model("player", f"player_wisp_{_c}", 12, 12, f"Огонёк для кооператива: {_ru}.", hitbox=[hb_circle(3, 6, 7)],
          tags=["player", "flicker"])(lambda c=_c: _recolor(_player_wisp(), {
              PLD: f"coop_{c}_dark", PLS: f"coop_{c}_dark", PLC: f"coop_{c}", PLL: ML}))


def _recolor(cv, mapping):
    for row in cv.px:
        for i, c in enumerate(row):
            if c in mapping:
                row[i] = mapping[c]
    return cv


@model("player", "player_hurt", 12, 12, "Кадр получения урона: белая вспышка.", tags=["player", "blink"])
def _player_hurt():
    return _recolor(_player_wisp(), {PLS: ML, PLC: ML, PLL: ML, PLD: HZ})


@model("player", "player_shield", 20, 20, "Огонёк под щитом.", hitbox=[hb_circle(3, 10, 11)], tags=["player", "pulse"])
def _player_shield():
    cv = Canvas(20, 20)
    cv.fill(T_ring(10, 10, 9.6, 8.6), PLL)
    cv.fill(T_circle(10, 10, 8.6), PLC, density=0.12)
    cv.blit(_player_wisp(), 4, 4)
    return cv


@model("player", "player_ghost", 12, 12, "Призрак: неуязвимость после урона или возрождение.", tags=["player", "blink"])
def _player_ghost():
    cv = _player_wisp()
    for y in range(12):
        for x in range(12):
            c = cv.px[y][x]
            if c is not None and c != PLD and (x + y) % 2:
                cv.px[y][x] = None
    return cv


@model("player", "player_dash_trail", 32, 12, "След рывка. Привязка — правый край, ставится позади игрока.",
       tags=["player", "fx"], anchor=(1, 0.5))
def _dash_trail():
    cv = Canvas(32, 12)
    cv.fill(T_poly([(0, 6), (28, 2.5), (32, 6), (28, 9.5)]), PLS, density=lambda x, y: x / 34)
    cv.fill(T_poly([(8, 6), (29, 4.5), (31, 6), (29, 7.5)]), PLL, density=lambda x, y: (x - 6) / 26)
    return cv


for _i in range(1, 5):
    model("player", f"player_fragment_{_i}", 4, 4, "Искорка игрока при «смерти» (разлетаются в стороны).",
          tags=["player", "fx", "spin"])(
        lambda s=_i: Canvas(4, 4).fill(T_poly(blob(2, 2, 1.9, 3, s * 11, jitter=0.25)), PLC if s % 2 else PLL))


# ===========================================================================
# ОКРУЖЕНИЕ (декор без урона)
# ===========================================================================


@model("props", "street_lamp", 16, 64, "Уличный фонарь (выключен). Привязка — низ столба.", tags=["decor"],
       anchor=(0.5, 1.0))
def _street_lamp():
    cv = Canvas(16, 64)
    cv.fill(T_rect(7, 6, 2, 56), INK)
    cv.vline(7, 6, 61, INKL)
    cv.fill(T_rect(5, 60, 6, 4), INK)
    cv.fill(T_poly([(2, 5), (14, 5), (12, 2), (4, 2)]), INK)
    cv.fill(T_rect(4, 5, 8, 2), MD)
    return cv


@model("props", "street_lamp_lit", 48, 64, "Горящий фонарь с конусом света в тумане. Привязка — низ столба.",
       tags=["decor", "flicker"], anchor=(0.5, 1.0))
def _street_lamp_lit():
    cv = Canvas(48, 64)
    cv.fill(T_rect(23, 6, 2, 56), INK)
    cv.vline(23, 6, 61, INKL)
    cv.fill(T_rect(21, 60, 6, 4), INK)
    cv.fill(T_poly([(18, 5), (30, 5), (28, 2), (20, 2)]), INK)
    cv.fill(T_rect(20, 5, 8, 2), "lamp_light")
    cv.fill(T_poly([(20, 7), (28, 7), (46, 64), (2, 64)]), "lamp",
            density=lambda x, y: (0.34 - y / 230) * (1 - abs(x - 24) / (4 + (y - 7) * 0.4)), under=True)
    cv.fill(T_ellipse(24, 8, 9, 5), "lamp_light", density=0.4, under=True)
    return cv


HOUSE_MAP = {"k": O, "i": INK, "g": INKL, "r": "frame_dark", "R": "frame", "w": "lamp", "W": "lamp_light",
             "d": "lamp_deep", "m": MD}


def house(lit):
    w1, w2 = ("W", "w") if lit else ("g", "g")
    rows = [
        "........................kkk.....................",
        "...................kkkkkkRkkkkk.................",
        "..................kRRRRRRRRRRRRk................",
        ".................kRRRRRRRRRRRRRRk...............",
        "................kRRRRRRRRRRRRRRRRk..............",
        "...............kRRRRRRRRRRRRRRRRRRk.............",
        "..............kRRRRRRRRRRRRRRRRRRRRk............",
        ".............kRRRRRRRRRRRRRRRRRRRRRRk...........",
        "............kRRRRRRRRRRRRRRRRRRRRRRRRk..........",
        "...........krrrrrrrrrrrrrrrrrrrrrrrrrrk.........",
        "..........kkkkkkkkkkkkkkkkkkkkkkkkkkkkkk........",
        "............kiiiiiiiiiiiiiiiiiiiiiiiik..........",
        "............kiiiiiiiiiiiiiiiiiiiiiiiik..........",
        "............kiikkkkkkiiiiiiiikkkkkkiik..........",
        "............kiikWWwwkiiiiiiiikWWwwkiik..........",
        "............kiikWWwwkiiiiiiiikWWwwkiik..........",
        "............kiikkkkkkiiiiiiiikkkkkkiik..........",
        "............kiikwwddkiiiiiiiikwwddkiik..........",
        "............kiikwwddkiiiiiiiikwwddkiik..........",
        "............kiikkkkkkiiiiiiiikkkkkkiik..........",
        "............kiiiiiiiiiiiiiiiiiiiiiiiik..........",
        "............kiiiiiiiiiikkkkkiiiiiiiiik..........",
        "............kiiiiiiiiiikgggkiiiiiiiiik..........",
        "............kiiiiiiiiiikgggkiiiiiiiiik..........",
        "............kiiiiiiiiiikggWkiiiiiiiiik..........",
        "............kiiiiiiiiiikgggkiiiiiiiiik..........",
        "............kiiiiiiiiiikgggkiiiiiiiiik..........",
        "............kkkkkkkkkkkkkkkkkkkkkkkkkk..........",
    ]
    rows = [r.replace("W", w1).replace("w", w2).replace("d", "g" if not lit else "d") for r in rows]
    return Canvas(48, 28).ascii(rows, HOUSE_MAP)


model("props", "house_home", 48, 28, "Дом с горящими окнами — цель уровня, «дорога домой». Привязка — низ.",
      tags=["decor", "goal", "twinkle"], anchor=(0.5, 1.0))(lambda: house(True))
model("props", "house_dark", 48, 28, "Тёмный чужой дом по дороге. Привязка — низ.", tags=["decor"],
      anchor=(0.5, 1.0))(lambda: house(False))


@model("props", "bench", 32, 16, "Скамейка у дороги. Привязка — низ.", tags=["decor"], anchor=(0.5, 1.0))
def _bench():
    cv = Canvas(32, 16)
    cv.fill(T_union(T_rect(2, 2, 28, 2), T_rect(2, 5, 28, 2), T_rect(1, 9, 30, 2)), "lamp_deep")
    cv.hline(2, 29, 2, "lamp_dim")
    cv.hline(1, 30, 9, "lamp_dim")
    cv.fill(T_union(T_rect(4, 11, 2, 5), T_rect(26, 11, 2, 5), T_rect(4, 4, 2, 5), T_rect(26, 4, 2, 5)), INK)
    return cv.outline(O)


@model("props", "fence", 32, 16, "Секция забора. Бесшовно повторяется по горизонтали.", tags=["decor", "tile-x"],
       anchor=(0.5, 1.0))
def _fence():
    cv = Canvas(32, 16)
    for x in (2, 10, 18, 26):
        cv.fill(T_rect(x, 3, 3, 13), MD)
        cv.put(x + 1, 2, MD)
        cv.vline(x, 3, 15, MS)
    cv.fill(T_union(T_rect(0, 6, 32, 2), T_rect(0, 11, 32, 2)), MD)
    cv.hline(0, 31, 6, MS)
    return cv


@model("props", "tree_fog", 48, 64, "Силуэт дерева в тумане (для дневной сцены). Привязка — низ.",
       tags=["decor"], anchor=(0.5, 1.0))
def _tree_fog():
    cv = Canvas(48, 64)
    crown = T_union(T_circle(24, 20, 14), T_circle(14, 30, 10), T_circle(34, 29, 11), T_circle(24, 34, 10))
    cv.fill(crown, "fog_4")
    cv.fill(T_inter(crown, lambda x, y: y > 28), "fog_5", density=0.5)
    cv.fill(T_union(T_rect(22, 36, 4, 28), T_line(24, 44, 15, 34, 2), T_line(24, 42, 33, 33, 2)), "fog_5")
    cv.fill(T_inter(crown, lambda x, y: y < 16), "fog_3", density=0.4)
    return cv


@model("props", "building_fog", 64, 48, "Силуэт здания в тумане. Привязка — низ.", tags=["decor"], anchor=(0.5, 1.0))
def _building_fog():
    cv = Canvas(64, 48)
    cv.fill(T_union(T_rect(2, 8, 40, 40), T_rect(42, 22, 20, 26)), "fog_4")
    cv.fill(T_rect(2, 6, 36, 2), "fog_4")
    for y in range(13, 44, 7):
        for x in range(6, 38, 7):
            cv.fill(T_rect(x, y, 3, 3), "fog_5")
    cv.fill(T_rect(46, 28, 12, 3), "fog_5")
    return cv


@model("props", "road_sign_home", 16, 32, "Указатель «домой» со стрелкой. Привязка — низ.", tags=["decor", "goal"],
       anchor=(0.5, 1.0))
def _road_sign():
    cv = Canvas(16, 32)
    cv.fill(T_rect(7, 10, 2, 22), MD)
    cv.fill(T_poly([(1, 2), (11, 2), (15, 6), (11, 10), (1, 10)]), "sign_dark")
    cv.fill(T_poly([(2, 3), (11, 3), (14, 6), (11, 9), (2, 9)]), "sign")
    cv.fill(T_poly([(4, 4), (7, 4), (9, 6), (7, 8), (4, 8)]), ML)
    return cv.outline(O)


@model("props", "locker", 16, 40, "Шкафчик коридора. Привязка — низ.", tags=["decor"], anchor=(0.5, 1.0))
def _locker():
    cv = Canvas(16, 40)
    cv.shade(T_rect(1, 1, 14, 38), "hall_5", "hall_7", "hall_4")
    for y in range(5, 13, 2):
        cv.hline(4, 11, y, "hall_3")
    cv.fill(T_rect(11, 19, 2, 4), "hall_9")
    cv.fill(T_rect(6, 30, 4, 2), "hall_3")
    return cv.outline("hall_1")


@model("props", "locker_open", 16, 40, "Открытый шкафчик. Привязка — низ.", tags=["decor"], anchor=(0.5, 1.0))
def _locker_open():
    cv = Canvas(16, 40)
    cv.fill(T_rect(1, 1, 14, 38), "hall_2")
    cv.fill(T_rect(2, 14, 12, 1), "hall_4")
    cv.fill(T_rect(5, 4, 5, 9), "hall_3")
    cv.fill(T_rect(1, 1, 3, 38), "hall_6")
    cv.vline(1, 1, 38, "hall_8")
    return cv.outline("hall_1")


@model("props", "double_door", 48, 64, "Стеклянные двери в красной раме — выход из коридора. Привязка — низ.",
       tags=["decor", "goal"], anchor=(0.5, 1.0))
def _double_door():
    cv = Canvas(48, 64)
    cv.fill(T_rect(0, 0, 48, 64), "frame")
    cv.fill(T_rect(3, 14, 42, 50), "hall_3")
    cv.vline(0, 0, 63, "frame_light")
    for x0 in (5, 25):
        cv.fill(T_rect(x0, 16, 18, 48), "hall_4")
        cv.fill(T_rect(x0 + 2, 18, 14, 44), "hall_8")
        cv.fill(T_rect(x0 + 2, 18, 14, 22), "hall_9")
        cv.fill(T_rect(x0 + 1, 42, 16, 2), "hall_6")
    cv.fill(T_rect(3, 3, 42, 9), "hall_2")
    cv.fill(T_rect(19, 5, 10, 5), "sign")
    cv.fill(T_rect(21, 6, 2, 3), "hall_10")
    cv.fill(T_rect(24, 7, 3, 1), "hall_10")
    return cv


@model("props", "exit_sign", 16, 8, "Табличка выхода со стрелкой.", tags=["decor", "flicker"])
def _exit_sign():
    cv = Canvas(16, 8)
    cv.fill(T_rect(0, 0, 16, 8), "sign_dark")
    cv.fill(T_rect(1, 1, 14, 6), "sign")
    cv.fill(T_poly([(3, 4), (6, 1.5), (6, 3), (9, 3), (9, 5), (6, 5), (6, 6.5)]), "hall_10")
    cv.fill(T_rect(11, 2, 2, 4), "hall_10")
    return cv


@model("props", "ceiling_lamp", 32, 8, "Потолочная лампа дневного света.", tags=["decor", "flicker"])
def _ceiling_lamp():
    cv = Canvas(32, 8)
    cv.fill(T_rect(1, 1, 30, 3), "hall_4")
    cv.fill(T_rect(2, 3, 28, 2), "hall_10")
    cv.fill(T_rect(0, 5, 32, 3), "hall_9", density=0.35)
    return cv


@model("props", "fire_extinguisher", 8, 16, "Огнетушитель на стене коридора.", tags=["decor"], anchor=(0.5, 1.0))
def _extinguisher():
    return Canvas(8, 16).ascii([
        "..kkk...", ".kk.k...", "..kkkk..", "..rRRr..", ".rRLRRr.", ".rRLRRr.", ".rRLRRr.", ".rRLRRr.",
        ".rRRRRr.", ".rRRRRr.", ".rRRRRr.", ".rRRRRr.", ".rRRRRr.", ".rrrrrr.", "..rrrr..", "........",
    ], {"k": O, "r": "frame_dark", "R": "frame", "L": "frame_light"})


# ===========================================================================
# ЭФФЕКТЫ
# ===========================================================================

for _name, _color, _ru in [("white", ML, "белое"), ("hazard", HZ, "огненное"), ("player", PLC, "тёплое"),
                           ("lamp", "lamp", "фонарное")]:
    model("fx", f"glow_soft_{_name}", 32, 32, f"Мягкое {_ru} свечение дизерингом. Подкладывается под объекты.",
          tags=["fx", "pulse"])(lambda c=_color: Canvas(32, 32).fill(
              T_circle(16, 16, 16), c, density=lambda x, y: 0.75 * (1 - math.hypot(x - 16, y - 16) / 16)))


@model("fx", "beam_flare", 32, 32, "Блик в начале или конце луча.", tags=["fx", "flicker"])
def _beam_flare():
    cv = Canvas(32, 32)
    cv.fill(T_poly(star(16, 16, 15, 2.2, 4)), CORE)
    cv.fill(T_poly(star(16, 16, 8, 1.6, 4, rot=-45)), CORE)
    cv.fill(T_circle(16, 16, 3), ML)
    cv.fill(T_circle(16, 16, 10), HOT, density=lambda x, y: 0.6 - math.hypot(x - 16, y - 16) / 18, under=True)
    return cv


@model("fx", "flash_burst", 64, 64, "Вспышка на сильную долю (экранный акцент).", tags=["fx", "expand"])
def _flash():
    cv = Canvas(64, 64)
    cv.fill(T_poly(star(32, 32, 31, 7, 16)), ML, density=lambda x, y: 1.05 - math.hypot(x - 32, y - 32) / 32)
    cv.fill(T_circle(32, 32, 7), ML)
    return cv


@model("fx", "beat_ring", 64, 64, "Тонкое кольцо, расходится на каждый удар музыки.", tags=["fx", "expand"])
def _beat_ring():
    return Canvas(64, 64).fill(T_ring(32, 32, 30.5, 29.5), ML)


@model("fx", "hit_spark", 32, 32, "Искры от попадания.", tags=["fx", "expand"])
def _hit_spark():
    cv = Canvas(32, 32)
    for i in range(8):
        a = i * 45 + 22.5
        r = 15 if i % 2 == 0 else 10
        x0, y0 = polar(16, 16, 4, a)
        x1, y1 = polar(16, 16, r, a)
        cv.bline(int(x0), int(y0), int(x1), int(y1), ML if i % 2 == 0 else HOT)
    cv.fill(T_circle(16, 16, 2), ML)
    return cv


@model("fx", "speed_lines", 64, 32, "Линии скорости для рывков.", tags=["fx", "flicker"])
def _speed_lines():
    cv = Canvas(64, 32)
    for y, x0, x1 in [(4, 10, 58), (9, 2, 40), (13, 18, 63), (18, 0, 48), (22, 12, 56), (26, 5, 35), (30, 22, 63)]:
        cv.fill(T_rect(x0, y, x1 - x0, 1), ML, density=lambda x, yy, a=x0, b=x1: 1 - abs((x - a) / (b - a) - 0.5) * 2)
    return cv


@model("fx", "hazard_stripes", 32, 32, "Бесшовная текстура полос для зон предупреждения.",
       tags=["fx", "telegraph", "tile"])
def _hazard_stripes():
    return Canvas(32, 32).fill(lambda x, y: ((int(x) + int(y)) // 4) % 2 == 0, HZ2, density=0.5)


@model("fx", "telegraph_corners", 32, 32, "Уголки-рамка для выделения зоны атаки.", tags=["fx", "telegraph", "blink"])
def _corners():
    cv = Canvas(32, 32)
    for x, y, dx, dy in [(0, 0, 1, 1), (31, 0, -1, 1), (0, 31, 1, -1), (31, 31, -1, -1)]:
        for i in range(8):
            for t in (0, 1):
                cv.put(x + dx * i, y + dy * t, HZ)
                cv.put(x + dx * t, y + dy * i, HZ)
    return cv


@model("fx", "smoke_puff", 16, 16, "Облачко дыма после взрыва.", tags=["fx", "expand"])
def _smoke():
    cv = Canvas(16, 16)
    cv.fill(T_union(T_circle(6, 9, 4.5), T_circle(10, 7, 5), T_circle(9, 11, 3.6)), "fog_5")
    cv.fill(T_union(T_circle(9, 6, 2.6), T_circle(5, 8, 2)), "fog_3")
    return cv


def fog_wisp(seed):
    cv = Canvas(64, 16)
    rng = random.Random(seed)
    blobs = [(rng.uniform(10, 54), rng.uniform(6, 10), rng.uniform(6, 12), rng.uniform(3, 5)) for _ in range(4)]

    def dens(x, y):
        v = max(1 - ((x - bx) / rx) ** 2 - ((y - by) / ry) ** 2 for bx, by, rx, ry in blobs)
        return 0.6 * v
    return cv.fill(lambda x, y: True, "fog_1", density=dens)


for _i in range(1, 4):
    model("fx", f"fog_wisp_{_i}", 64, 16, "Клочок тумана: медленно плывёт поверх сцены.", tags=["fx", "drift"])(
        lambda s=_i: fog_wisp(s))

model("fx", "raindrop", 2, 8, "Капля дождя для ночной сцены.", tags=["fx"])(
    lambda: Canvas(2, 8).fill(T_rect(0, 0, 1, 8), "night_5").fill(T_rect(1, 5, 1, 3), "moon_shade"))
model("fx", "dust_dot", 3, 3, "Пылинка в свете ламп.", tags=["fx", "twinkle"])(
    lambda: Canvas(3, 3).ascii([".s.", "sws", ".s."], STAR_MAP))
model("fx", "ember", 3, 3, "Тлеющая искра от огненных атак.", tags=["fx", "twinkle"])(
    lambda: Canvas(3, 3).ascii([".r.", "rhr", ".r."], SPARK_MAP))
model("fx", "trail_dot", 3, 3, "Точка следа за огоньком.", tags=["fx", "player"])(
    lambda: Canvas(3, 3).ascii([".p.", "plp", ".p."], WISP_MAP))


# ===========================================================================
# ИНТЕРФЕЙС
# ===========================================================================


@model("ui", "health_pip_full", 8, 8, "Жизнь: полная (маленький огонёк).", tags=["ui"])
def _pip_full():
    return Canvas(8, 8).ascii(["...o....", "..opo...", "..oplo..", ".opllpo.", ".opllpo.", ".osppso.", "..oooo..",
                               "........"], WISP_MAP)


@model("ui", "health_pip_empty", 8, 8, "Жизнь: потеряна.", tags=["ui"])
def _pip_empty():
    return Canvas(8, 8).ascii(["...o....", "..o.o...", "..o..o..", ".o....o.", ".o....o.", ".o....o.", "..oooo..",
                               "........"], WISP_MAP)


@model("ui", "beat_marker", 8, 8, "Метка доли на шкале ритма.", tags=["ui", "pulse"])
def _beat_marker():
    return Canvas(8, 8).fill(T_circle(4, 4, 2.4), UI).outline(UID)


@model("ui", "beat_marker_strong", 8, 8, "Метка сильной доли.", tags=["ui", "pulse"])
def _beat_marker_strong():
    return Canvas(8, 8).fill(T_circle(4, 4, 3.4), UI).fill(T_circle(3.5, 3.5, 1.2), ML).outline(UID)


@model("ui", "progress_bar_frame", 128, 8, "Рамка полосы прогресса пути домой.", tags=["ui", "stretch-x"])
def _bar_frame():
    cv = Canvas(128, 8)
    cv.fill(T_rect(1, 1, 126, 6), UID)
    cv.fill(T_rect(2, 2, 124, 4), INK)
    return cv.outline(O)


@model("ui", "progress_bar_fill", 128, 8, "Заливка полосы прогресса (обрезать по доле пути).", tags=["ui", "stretch-x"])
def _bar_fill():
    cv = Canvas(128, 8)
    cv.fill(T_rect(2, 2, 124, 4), UI)
    cv.hline(2, 125, 2, ML)
    cv.hline(2, 125, 5, UID)
    return cv


@model("ui", "home_icon", 16, 16, "Значок дома — цель уровня на карте.", tags=["ui", "goal", "pulse"])
def _home_icon():
    return Canvas(16, 16).ascii([
        "................",
        ".......kk.......",
        "......kRRk.kk...",
        ".....kRRRRkRk...",
        "....kRRRRRRRk...",
        "...kRRRRRRRRRk..",
        "..kRRRRRRRRRRRk.",
        ".kkkkkkkkkkkkkkk",
        "..kiiiiiiiiiik..",
        "..kikkkiikkkik..",
        "..kikWwiikWwik..",
        "..kikwdiikwdik..",
        "..kikkkiikkkik..",
        "..kiiiikkiiiik..",
        "..kiiiikgkiiik..",
        "..kkkkkkkkkkkk..",
    ], HOUSE_MAP)


@model("ui", "key_icon", 12, 8, "Ключ от дома (собирается на уровне).", tags=["ui", "goal", "twinkle"])
def _key_icon():
    return Canvas(12, 8).ascii([
        "............",
        ".ooo........",
        "olplo.......",
        "op.pooooooo.",
        "olplplpplpo.",
        ".ooo.o.oo.o.",
        "............",
        "............",
    ], WISP_MAP)


@model("ui", "map_pin", 12, 16, "Метка «ты здесь» на карте пути.", tags=["ui", "pulse"])
def _map_pin():
    cv = Canvas(12, 16)
    cv.shade(T_union(T_circle(6, 6, 4.8), T_poly([(2, 8), (10, 8), (6, 15)])), PLC, PLL, PLS)
    cv.fill(T_circle(6, 6, 1.8), PLD)
    return cv.outline(PLD)


@model("ui", "checkpoint_marker", 16, 16, "Флажок контрольной точки.", tags=["ui"])
def _checkpoint():
    cv = Canvas(16, 16)
    cv.fill(T_rect(4, 1, 1, 14), ML)
    cv.fill(T_poly([(5, 2), (14, 5), (5, 8)]), UI)
    cv.fill(T_rect(2, 14, 6, 2), UID)
    return cv.outline(O)


@model("ui", "level_node", 16, 16, "Узел уровня на карте: открыт.", tags=["ui", "pulse"])
def _level_node():
    return Canvas(16, 16).fill(T_circle(8, 8, 6.4), UID).fill(T_circle(8, 8, 3), PLC).outline(UI)


@model("ui", "level_node_cleared", 16, 16, "Узел уровня: пройден.", tags=["ui"])
def _level_cleared():
    cv = Canvas(16, 16).fill(T_circle(8, 8, 6.4), UID)
    cv.pixels([(5, 8), (6, 9), (7, 10), (8, 9), (9, 8), (10, 7), (11, 6)], UI)
    cv.pixels([(5, 7), (6, 8), (7, 9), (8, 8), (9, 7), (10, 6)], ML)
    return cv.outline(UI)


@model("ui", "level_node_locked", 16, 16, "Узел уровня: закрыт.", tags=["ui"])
def _level_locked():
    cv = Canvas(16, 16).fill(T_circle(8, 8, 6.4), INK)
    cv.fill(T_rect(6, 8, 4, 3), MD)
    cv.pixels([(6, 7), (6, 6), (7, 5), (8, 5), (9, 6), (9, 7)], MD)
    return cv.outline(INKL)
