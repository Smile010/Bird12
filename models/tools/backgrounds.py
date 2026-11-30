"""Пиксельные фоны 320×180 по мотивам фотографий: туманное поле у дороги и зелёный коридор.

Сцены считаются как маленькие 3D-сцены (перспектива, свет, туман по расстоянию,
отражения на полу), а потом сводятся к палитре упорядоченным дизерингом —
так получается настоящий пиксель-арт с ограниченным набором цветов.
"""
from __future__ import annotations

import math
import random

from pixel import Canvas, PALETTE, RGB, bayer, quantize, ramp_pick

W, H = 320, 180


# ---------------------------------------------------------------------------
# Шум и цвет


def hash2(ix, iy, seed=0):
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = hash2(ix, iy, seed), hash2(ix + 1, iy, seed)
    c, d = hash2(ix, iy + 1, seed), hash2(ix + 1, iy + 1, seed)
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy


def fbm(x, y, seed=0, octaves=3):
    total, amp, norm = 0.0, 1.0, 0.0
    for i in range(octaves):
        total += vnoise(x, y, seed + i * 17) * amp
        norm += amp
        x, y, amp = x * 2.03, y * 2.03, amp * 0.5
    return total / norm


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ===========================================================================
# Туманное поле у дороги
# ===========================================================================

DAY_COLORS = ["fog_0", "fog_1", "fog_2", "fog_3", "fog_4", "fog_5", "fog_6", "mist_green_1", "mist_green_2",
              "grass_light", "grass", "grass_dark", "grass_deep", "curb_light", "curb", "road_light", "road",
              "road_dark", "road_deep"]
NIGHT_COLORS = ["night_0", "night_1", "night_2", "night_3", "night_4", "night_5", "night_grass", "night_grass_light",
                "night_warm_1", "night_warm_2", "lamp_light", "lamp", "lamp_dim", "lamp_deep", "road_deep", "road_dark"]

VPY, FOCAL, CAM_H = 96.0, 160.0, 1.5
# Силуэты вдали (экранные координаты): здания слева и по центру, деревья справа.
SILHOUETTES = [
    ("poly", [(0, 66), (40, 64), (46, 68), (46, 104), (0, 104)], 0.42),
    ("poly", [(46, 84), (64, 84), (64, 104), (46, 104)], 0.32),
    ("poly", [(84, 95), (112, 95), (112, 104), (84, 104)], 0.24),
    ("poly", [(122, 91), (162, 90), (162, 104), (122, 104)], 0.3),
    ("tree", (252, 92, 11), 0.34), ("tree", (270, 88, 13), 0.36), ("tree", (292, 90, 12), 0.34),
    ("tree", (312, 89, 13), 0.36), ("tree", (236, 96, 8), 0.26),
]
NIGHT_WINDOWS = [(10, 74), (18, 74), (26, 80), (10, 86), (34, 86), (52, 90), (140, 96)]
LAMPS = [(-4.6, 9.6), (5.4, 12.6)]  # фонари на траве за бордюром (мировые x, z)
LAMP_HEIGHT = 4.0


def _inside_sil(kind, data, x, y):
    if kind == "poly":
        from pixel import point_in_poly
        return point_in_poly(x, y, data)
    cx, cy, r = data
    wob = 1 + 0.18 * math.sin(x * 0.9) * math.cos(y * 0.7)
    return (x - cx) ** 2 + ((y - cy) * 1.25) ** 2 <= (r * wob) ** 2 or (cy <= y <= 104 and abs(x - cx) < r * 0.9)


def lamp_screen(lx, lz):
    sx = 160 + lx * FOCAL / lz
    head = VPY - (LAMP_HEIGHT - CAM_H) * FOCAL / lz
    base = VPY + CAM_H * FOCAL / lz
    return sx, head, base


def fog_field(night=False):
    if night:
        sky_top, sky_hor, fog_col = (11, 15, 24), (40, 50, 66), (36, 45, 60)
        sil_col, light_k = (14, 19, 28), 0.3
    else:
        sky_top, sky_hor, fog_col = (236, 239, 239), (196, 202, 200), (192, 199, 196)
        sil_col, light_k = (138, 146, 142), 1.0
    lamp_col = (255, 214, 140)
    zone = [[""] * W for _ in range(H)]
    buf = [[None] * W for _ in range(H)]
    lamp_pts = [lamp_screen(lx, lz) for lx, lz in LAMPS] if night else []
    moon = (252.0, 34.0)

    for sy in range(H):
        fy = sy + 0.5
        for sx in range(W):
            fx = sx + 0.5
            if fy < VPY:
                t = (fy / VPY) ** 1.5
                col = mix(sky_top, sky_hor, t)
                n = fbm(fx / 60, fy / 22, 5)
                col = mix(col, scale(fog_col, 1.06 if not night else 1.3), 0.25 * smooth((n - 0.45) * 3))
                zone[sy][sx] = "sky"
                z = 1e9
            else:
                z = CAM_H * FOCAL / (fy - VPY)
                x = (fx - 160) * z / FOCAL
                zc = 7.2 + 0.11 * x
                if z < zc - 0.9:
                    zone[sy][sx] = "road"
                    n = fbm(x * 2.5, z * 2.5, 1)
                    v = 46 + n * 16
                    col = (v, v + 4, v + 10)
                    if hash2(int(x * 36), int(z * 36), 7) > 0.92:
                        col = scale(col, 1.22)
                    zs = zc - 2.75
                    if abs(z - zs) < 0.045 * (1 + z * 0.1):
                        col = (80, 86, 94)
                    elif z > zs:
                        col = scale(col, 0.9)
                elif z < zc - 0.38:
                    zone[sy][sx] = "curb_face"
                    col = (34, 37, 42)
                elif z < zc:
                    zone[sy][sx] = "curb"
                    col = scale((152, 158, 160), 0.9 + 0.12 * hash2(int(x * 6), 0, 3))
                else:
                    zone[sy][sx] = "grass"
                    d = z - zc
                    n = fbm(x * 1.4, z * 1.4, 3)
                    col = mix((80, 94, 42), (114, 128, 64), n)
                    if fbm(x * 0.45, z * 0.45, 9) > 0.6:
                        col = mix(col, (126, 126, 84), 0.35)
                    if d > 9:
                        col = mix(col, (146, 154, 128), min(1.0, (d - 9) / 10))
                if night:
                    col = scale(col, light_k)
                    for lx, lz in LAMPS:
                        d2 = (x - lx) ** 2 + (z - lz) ** 2
                        col = add(col, scale(lamp_col, 0.55 * math.exp(-d2 / (2 * 1.9 ** 2))))
                f = 1 - math.exp(-max(0.0, z - 3.0) / 24)
                col = mix(col, fog_col, f)

            # силуэты в дымке у горизонта
            if fy < 104.5:
                for kind, data, alpha in SILHOUETTES:
                    if _inside_sil(kind, data, fx, fy):
                        a = alpha * (0.75 + 0.5 * fbm(fx / 9, fy / 9, 11)) * (1.6 if night else 1.0)
                        col = mix(col, sil_col, min(0.9, a))
                        zone[sy][sx] = "sil"
                        break
            # полоса тумана над полем
            if 88 < fy < 116:
                band = math.exp(-((fy - 101) / 7) ** 2) * smooth((fbm(fx / 40, fy / 6, 21) - 0.35) * 2.5)
                col = mix(col, scale(fog_col, 1.08 if not night else 1.15), 0.55 * band)
            if night:
                for lsx, lhead, _ in lamp_pts:
                    d2 = (fx - lsx) ** 2 + (fy - lhead) ** 2
                    col = add(col, scale(lamp_col, 0.85 * math.exp(-d2 / (2 * 9.0 ** 2))))
                d2 = (fx - moon[0]) ** 2 + (fy - moon[1]) ** 2
                col = add(col, scale((70, 82, 100), 0.6 * math.exp(-d2 / (2 * 20.0 ** 2))))
            buf[sy][sx] = (min(255, col[0]), min(255, col[1]), min(255, col[2]))

    cv = quantize(buf, NIGHT_COLORS if night else DAY_COLORS, spread=16)
    if night:
        from pixel import T_circle
        cv.fill(T_circle(moon[0], moon[1], 8.5), "moon_dark", density=0.5)
        cv.fill(T_circle(moon[0] - 0.5, moon[1] - 0.5, 7.2), "moon_shade", density=0.7)
        cv.fill(T_circle(moon[0] - 1.5, moon[1] - 1.5, 4.5), "moon", density=0.45)
        for x, y in NIGHT_WINDOWS:
            cv.put(x, y, "lamp_dim")
            cv.put(x + 1, y, "lamp_dim")
    _cracks(cv, zone, "night_0" if night else "road_dark")
    _tufts(cv, zone, "night_grass" if night else "grass_dark")
    if night:
        for lsx, lhead, lbase in lamp_pts:
            x = int(lsx)
            cv.vline(x, int(lhead) + 2, int(lbase), "night_0")
            cv.vline(x + 1, int(lhead) + 2, int(lbase), "night_1")
            cv.hline(x - 2, x + 3, int(lhead), "lamp_light")
            cv.hline(x - 1, x + 2, int(lhead) + 1, "lamp")
            cv.hline(x - 2, x + 3, int(lhead) - 1, "night_1")
    return cv


def _cracks(cv, zone, color):
    rng = random.Random(4)
    for _ in range(9):
        x, y = rng.uniform(10, 310), rng.uniform(146, 178)
        a = rng.uniform(-0.6, 0.6) + (math.pi if rng.random() < 0.5 else 0)
        for step in range(rng.randint(10, 24)):
            a += rng.uniform(-0.5, 0.5)
            nx, ny = x + math.cos(a) * 3, y + math.sin(a) * 1.6
            if not (0 <= int(nx) < W and 0 <= int(ny) < H) or zone[int(ny)][int(nx)] != "road":
                break
            cv.bline(int(x), int(y), int(nx), int(ny), color)
            if rng.random() < 0.12:
                bx, by = nx + rng.uniform(-4, 4), ny + rng.uniform(1, 4)
                if 0 <= int(bx) < W and 0 <= int(by) < H and zone[int(by)][int(bx)] == "road":
                    cv.bline(int(nx), int(ny), int(bx), int(by), color)
            x, y = nx, ny


def _tufts(cv, zone, color):
    rng = random.Random(8)
    for x in range(W):
        for y in range(100, H - 1):
            if zone[y][x] == "grass" and zone[y + 1][x] == "curb":
                if rng.random() < 0.45:
                    cv.put(x, y + 1, color)
                break


def fog_drift(night=False):
    """Прозрачный слой тумана для анимации: бесшовно повторяется по горизонтали."""
    cv = Canvas(W, H)
    rng = random.Random(12)
    waves = [(k, rng.uniform(0, 6.28), rng.uniform(0.5, 1.0) / k ** 0.6) for k in (1, 2, 3, 5, 8)]
    color = "night_4" if night else "fog_1"
    for y in range(H):
        for x in range(W):
            n = sum(a * math.sin(2 * math.pi * k * (x + 0.5) / W + p + y * 0.045 * k) for k, p, a in waves)
            band = math.exp(-((y - 104) / 20) ** 2) + 0.5 * math.exp(-((y - 58) / 14) ** 2)
            d = band * smooth((n + 0.4) / 1.8) * 0.55
            if d > bayer(x, y):
                cv.px[y][x] = color
    return cv


# ===========================================================================
# Зелёный коридор
# ===========================================================================

HALL_RAMP = [f"hall_{i}" for i in range(11)]
FRAME_RAMP = ["hall_0", "frame_dark", "frame", "frame_light"]
SIGN_RAMP = ["sign_dark", "sign", "hall_10"]

C_VPX, C_VPY, C_F = 160.0, 80.0, 150.0
HW, FLOOR, CEIL, ZEND = 1.3, -1.55, 1.45, 9.5
LAMP_Z = [1.6, 3.6, 5.6, 7.6, 9.0]
SCONCE_Z = [3.0, 6.6]


def _lamp_panel(x, z, lz, soft=False):
    if not soft:
        return abs(x) < 0.32 and abs(z - lz) < 0.28
    ex = 1 - smooth((abs(x) - 0.3) / 0.35)
    ez = 1 - smooth((abs(z - lz) - 0.25) / 1.1)
    return ex * ez


def _door_glass(bx, by):
    """0..1 яркость стекла дверей в конце коридора (за ними освещённый холл)."""
    if abs(bx) >= 0.82 or by >= 0.8 or abs(bx) < 0.05:
        return 0.0
    u = abs(bx)
    if u < 0.1 or u > 0.76 or by > 0.74 or by < FLOOR + 0.06:
        return 0.0  # металлическая рама створки
    if -0.47 < by < -0.4:
        return 0.0  # ручка-штанга
    v = 0.6 + 0.4 * (by - FLOOR) / (0.8 - FLOOR)
    # тень человека за правой створкой
    if 0.28 < bx < 0.58 and ((bx - 0.43) ** 2 / 0.012 + (by - 0.25) ** 2 / 0.02 < 1 or (0.3 < bx < 0.56 and by < 0.12)):
        v *= 0.35
    # плакаты на левой створке
    if -0.62 < bx < -0.38 and 0.05 < by < 0.42:
        v *= 0.55
    return v


def _emissive(surface, p, lamps_on, sconces_on, soft):
    x, y, z = p
    if surface == "ceil":
        return sum(2.4 * (_lamp_panel(x, z, lz, True) if soft else (1.0 if _lamp_panel(x, z, lz) else 0.0))
                   for lz, on in zip(LAMP_Z, lamps_on) if on)
    if surface == "right":
        e = 0.0
        for sz, on in zip(SCONCE_Z, sconces_on):
            if on:
                if soft:
                    e += 1.6 * (1 - smooth((abs(z - sz) - 0.1) / 0.5)) * (1 - smooth((abs(y - 0.68) - 0.12) / 0.4))
                elif abs(z - sz) < 0.11 and abs(y - 0.68) < 0.13:
                    e += 1.8
        return e
    if surface == "end":
        if soft:
            return 0.45 * (1 - smooth((abs(x) - 0.6) / 0.4)) * (1 - smooth((y - 0.4) / 0.6))
        g = _door_glass(x, y)
        if abs(x) < 0.17 and 1.06 < y < 1.24:
            g = max(g, 0.9)
        return 0.75 * g
    return 0.0


def corridor(mode="on"):
    lamps_on = {"on": [1, 1, 1, 1, 1], "flicker": [1, 0, 1, 1, 0], "dark": [0, 0, 0, 0, 0]}[mode]
    sconces_on = {"on": [1, 1], "flicker": [0, 1], "dark": [0, 0]}[mode]
    door_i = 1.0 if mode != "dark" else 0.7
    lights = [((0.0, CEIL - 0.05, lz), 1.0) for lz, on in zip(LAMP_Z, lamps_on) if on]
    lights += [((HW - 0.08, 0.68, sz), 0.45) for sz, on in zip(SCONCE_Z, sconces_on) if on]
    lights.append(((0.0, -0.1, ZEND - 0.25), 1.1 * door_i))

    def irradiance(p, n, spec_k=0.0):
        e, s = 0.03, 0.0
        vx, vy, vz = -p[0], -p[1], -p[2]
        vl = math.sqrt(vx * vx + vy * vy + vz * vz) or 1
        vx, vy, vz = vx / vl, vy / vl, vz / vl
        for (lx, ly, lz), inten in lights:
            dx, dy, dz = lx - p[0], ly - p[1], lz - p[2]
            d2 = dx * dx + dy * dy + dz * dz
            dl = math.sqrt(d2) or 1
            dx, dy, dz = dx / dl, dy / dl, dz / dl
            cos = n[0] * dx + n[1] * dy + n[2] * dz
            e += inten * max(0.0, cos) / (1 + 0.55 * d2) + 0.06 * inten / (1 + d2)
            if spec_k:
                hx, hy, hz = dx + vx, dy + vy, dz + vz
                hl = math.sqrt(hx * hx + hy * hy + hz * hz) or 1
                nh = max(0.0, (n[0] * hx + n[1] * hy + n[2] * hz) / hl)
                s += spec_k * inten * nh ** 28 / (1 + 0.25 * d2)
        return e, s

    blooms = []
    for lz, on in zip(LAMP_Z, lamps_on):
        if on:
            blooms.append((C_VPX, C_VPY - (CEIL - 0.03) * C_F / lz, 26.0 / lz, 0.55))
    blooms.append((C_VPX, C_VPY - 0.0 * C_F / ZEND, 34.0 / ZEND * 1.4, 0.35 * door_i))
    blooms.append((C_VPX, C_VPY - 1.15 * C_F / ZEND, 1.6, 0.6))

    out = Canvas(W, H)
    for sy in range(H):
        for sx in range(W):
            dx = (sx + 0.5 - C_VPX) / C_F
            dy = -(sy + 0.5 - C_VPY) / C_F
            hits = [(ZEND, "end")]
            if dx < 0:
                hits.append((-HW / dx, "left"))
            if dx > 0:
                hits.append((HW / dx, "right"))
            if dy < 0:
                hits.append((FLOOR / dy, "floor"))
            if dy > 0:
                hits.append((CEIL / dy, "ceil"))
            t, surf = min(hits)
            p = (dx * t, dy * t, t)
            x, y, z = p
            mat, lum = "hall", 0.0

            if surf == "floor":
                u, w = (x / 0.5) % 1, (z / 0.5) % 1
                alb = 0.1 if (u < 0.05 or w < 0.05) else 0.26 + 0.05 * hash2(int(x / 0.5 + 9), int(z / 0.5))
                e, _ = irradiance(p, (0, 1, 0))
                lum = alb * e
                # отражение: луч отражается от глянцевого пола
                rdy = -dy
                cands = [((CEIL - FLOOR) / rdy, "ceil")]
                if dx:
                    cands.append(((HW - x * math.copysign(1, dx)) / abs(dx), "right" if dx > 0 else "left"))
                s_end = ZEND - z
                s, rs = min(cands)
                rp = (x + dx * s, FLOOR + rdy * s, z + s)
                refl = _emissive(rs, rp, lamps_on, sconces_on, True) if s < s_end else 0.0
                # плавный переход между отражением потолка и дверей, без резкой границы
                ep = (x + dx * s_end, FLOOR + rdy * s_end, ZEND)
                wgt = smooth((s - s_end) / 3 + 0.5)
                lum += 0.5 * ((1 - wgt) * refl + wgt * _emissive("end", ep, lamps_on, sconces_on, True))
            elif surf == "ceil":
                u, w = (x / 0.6 + 0.5) % 1, (z / 0.6) % 1
                alb = 0.08 if (u < 0.05 or w < 0.05) else 0.2
                if any(0.75 < x < 1.05 and 0.9 < (z - lz) < 1.2 for lz in LAMP_Z):
                    alb = 0.05
                e, _ = irradiance(p, (0, -1, 0))
                lum = alb * e
                for lz, on in zip(LAMP_Z, lamps_on):
                    if _lamp_panel(x, z, lz):
                        edge = abs(x) > 0.28 or abs(z - lz) > 0.24
                        lum = (0.9 if edge else 2.6) if on else (0.12 if edge else 0.2)
            elif surf == "left":
                n = (1, 0, 0)
                if y < FLOOR + 0.08:
                    alb, spec = 0.07, 0.0
                elif y < 0.95:
                    u = (z / 0.55) % 1
                    alb, spec = 0.28, 0.9
                    if u < 0.05:
                        alb, spec = 0.05, 0.0
                    elif 0.62 < y < 0.82 and (y * 45) % 1 < 0.45 and 0.25 < u < 0.75:
                        alb, spec = 0.08, 0.2
                    elif -0.06 < y < 0.08 and 0.8 < u < 0.87:
                        alb = 0.6
                    elif 0.86 < y < 0.91 and 0.4 < u < 0.6:
                        alb = 0.45
                elif y < 1.0:
                    alb, spec = 0.36, 0.3
                else:
                    alb, spec = 0.17, 0.0
                if 7.9 < z < 8.15 and -0.55 < y < 0.12:
                    mat, alb, spec = "frame", 0.7, 0.4  # огнетушитель
                e, s = irradiance(p, n, spec)
                lum = alb * e + s
            elif surf == "right":
                n = (-1, 0, 0)
                if y < FLOOR + 0.08:
                    alb = 0.07
                else:
                    row = int((y - FLOOR) / 0.14)
                    off = 0.16 if row % 2 else 0.0
                    bi = int((z + off) / 0.32)
                    u, v = ((z + off) / 0.32) % 1, ((y - FLOOR) / 0.14) % 1
                    alb = 0.07 if (u < 0.07 or v < 0.13) else 0.14 + 0.09 * hash2(row, bi, 5)
                for z0, z1, y0, y1 in [(2.2, 2.7, -0.1, 0.85), (4.8, 5.15, 0.15, 0.75), (7.4, 7.9, -0.3, 0.6)]:
                    if z0 < z < z1 and y0 < y < y1:
                        border = z < z0 + 0.05 or z > z1 - 0.05 or y < y0 + 0.04 or y > y1 - 0.04
                        alb = 0.32 if border else 0.04
                e, s = irradiance(p, n, 0.15)
                lum = alb * e + s + _emissive("right", p, lamps_on, sconces_on, False)
            else:  # торцевая стена
                n = (0, 0, -1)
                ax = abs(x)
                if 0.84 < ax < 0.98 or (ax <= 0.98 and 0.82 < y < 0.94):
                    mat, alb = "frame", 0.75
                    e, _ = irradiance(p, n)
                    lum = alb * e + 0.15
                elif ax <= 0.84 and y >= 0.94:
                    if ax < 0.17 and 1.06 < y < 1.24:
                        mat = "sign"
                        arrow = (abs(x + 0.08) < 0.02 and 1.1 < y < 1.21) or (
                            abs(x + 0.08) < (1.14 - y) * 0.9 and 1.09 < y < 1.14)
                        lum = 1.4 if arrow else 0.6
                    else:
                        lum = 0.08 + 0.05 * (1 if (x * 7) % 1 < 0.1 else 0)
                elif ax <= 0.84:
                    g = _door_glass(x, y)
                    if g > 0:
                        lum = 0.95 * g * door_i
                    else:
                        e, s = irradiance(p, n, 0.4)
                        lum = 0.4 * e + s + 0.06
                else:
                    e, _ = irradiance(p, n)
                    lum = 0.14 * e

            # дымка по расстоянию
            haze = 1 - math.exp(-z / 26)
            lum = lum * (1 - haze) + 0.06 * haze
            for bx, by, sig, k in blooms:
                d2 = (sx + 0.5 - bx) ** 2 + (sy + 0.5 - by) ** 2
                lum += k * math.exp(-d2 / (2 * sig * sig))

            tone = 1 - math.exp(-1.55 * lum)
            if mat == "frame":
                c = ramp_pick(sx, sy, tone * 1.5, FRAME_RAMP)
            elif mat == "sign":
                c = ramp_pick(sx, sy, min(1.0, lum / 1.4), SIGN_RAMP)
            else:
                c = ramp_pick(sx, sy, tone, HALL_RAMP)
            out.px[sy][sx] = c
    return out


BACKGROUNDS = [
    ("fog_field", "Туманное утро у дороги: асфальт с трещинами, бордюр, трава, силуэты домов и деревьев в дымке.",
     lambda: fog_field(False), ["scene", "day"]),
    ("fog_field_night", "Та же дорога ночью: фонари в тумане, луна за дымкой, светятся далёкие окна.",
     lambda: fog_field(True), ["scene", "night"]),
    ("green_corridor", "Зелёный коридор: шкафчики, кирпичная стена, лампы, глянцевый пол, двери с табличкой выхода.",
     lambda: corridor("on"), ["scene", "indoor"]),
    ("green_corridor_flicker", "Кадр мигания: часть ламп погасла. Чередуй с green_corridor.",
     lambda: corridor("flicker"), ["scene", "indoor", "frame"]),
    ("green_corridor_dark", "Свет выключен: горят только табличка выхода и свет за дверью.",
     lambda: corridor("dark"), ["scene", "indoor", "frame"]),
    ("fog_drift_day", "Прозрачный слой тумана для дневной сцены. Бесшовный по горизонтали — двигай медленно.",
     lambda: fog_drift(False), ["overlay", "tile-x"]),
    ("fog_drift_night", "Прозрачный слой тумана для ночной сцены. Бесшовный по горизонтали.",
     lambda: fog_drift(True), ["overlay", "tile-x"]),
]
