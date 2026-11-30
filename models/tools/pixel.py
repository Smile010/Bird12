"""Мини-движок пиксельной графики без внешних зависимостей.

Холст хранит для каждого пикселя имя цвета из палитры (или None — прозрачно).
Фигуры задаются «тестами» — функциями test(x, y) -> bool, которые проверяют
центр пикселя. Сглаживания нет, поэтому края всегда чёткие, как в 8-битных играх.
Полупрозрачность заменяется упорядоченным дизерингом (матрица Байера 4×4).
"""
from __future__ import annotations

import math
import struct
import zlib

PALETTE = {
    # основа
    "outline": "#0E0F14",
    "ink": "#1B1E26",
    "ink_light": "#2C313D",
    # опасность — всё, что наносит урон
    "hazard_dark": "#5C1020",
    "hazard_deep": "#9C1B2C",
    "hazard": "#E0303A",
    "hazard_hot": "#FF7A3D",
    "hazard_core": "#FFE4B0",
    # игрок — тёплый огонёк, который ищет дорогу домой
    "player_dark": "#6B4A0A",
    "player_shade": "#C9961E",
    "player": "#FFD34E",
    "player_light": "#FFF4C8",
    "coop_violet_dark": "#45307F",
    "coop_violet": "#B08CFF",
    "coop_blue_dark": "#1B4A7A",
    "coop_blue": "#5CB8FF",
    "coop_mint_dark": "#1D6650",
    "coop_mint": "#6FE8C0",
    # луна и звёзды
    "moon_light": "#F2F4F7",
    "moon": "#C9D0DA",
    "moon_shade": "#8E98A8",
    "moon_dark": "#5A6475",
    "moon_night": "#2E3545",
    # интерфейс
    "ui": "#7FDCCB",
    "ui_dark": "#24564F",
    # туман (день)
    "fog_0": "#EEF1F0",
    "fog_1": "#DDE2E1",
    "fog_2": "#C9CFCD",
    "fog_3": "#B3BAB7",
    "fog_4": "#9AA29E",
    "fog_5": "#7F8884",
    "fog_6": "#646C69",
    "mist_green_1": "#A9B29C",
    "mist_green_2": "#8F9A7C",
    # трава
    "grass_light": "#8E9A52",
    "grass": "#6F7D3A",
    "grass_dark": "#535F2B",
    "grass_deep": "#3B4520",
    # бордюр и асфальт
    "curb_light": "#A2A8AA",
    "curb": "#7A8084",
    "road_light": "#4A5058",
    "road": "#353A41",
    "road_dark": "#272B31",
    "road_deep": "#1A1D22",
    # ночь
    "night_0": "#080B12",
    "night_1": "#0F1520",
    "night_2": "#18202E",
    "night_3": "#232D3E",
    "night_4": "#344052",
    "night_5": "#4B586B",
    "night_grass": "#1C2619",
    "night_grass_light": "#2C3A24",
    "night_warm_1": "#2E2C2C",
    "night_warm_2": "#4A3F33",
    "lamp_light": "#FFF2C4",
    "lamp": "#F2CF7A",
    "lamp_dim": "#B8934A",
    "lamp_deep": "#6E5530",
    # зелёный коридор
    "hall_0": "#030604",
    "hall_1": "#07100A",
    "hall_2": "#0C1A11",
    "hall_3": "#132718",
    "hall_4": "#1B3822",
    "hall_5": "#274D30",
    "hall_6": "#386642",
    "hall_7": "#55895A",
    "hall_8": "#86B97F",
    "hall_9": "#C3E8B2",
    "hall_10": "#F0FFE6",
    "frame_dark": "#4A1410",
    "frame": "#8C2A20",
    "frame_light": "#C0472F",
    "sign_dark": "#145C2C",
    "sign": "#3BD46A",
}

RGB = {k: (int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16)) for k, v in PALETTE.items()}

BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def bayer(x: int, y: int) -> float:
    return (BAYER4[y & 3][x & 3] + 0.5) / 16


# ---------------------------------------------------------------------------
# Геометрия и тесты фигур


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def regular(cx, cy, r, sides, rot=-90.0):
    return [polar(cx, cy, r, rot + i * 360 / sides) for i in range(sides)]


def star(cx, cy, ro, ri, points, rot=-90.0):
    return [polar(cx, cy, ro if i % 2 == 0 else ri, rot + i * 180 / points) for i in range(points * 2)]


def rotate_points(points, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in points]


def point_in_poly(x, y, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def seg_dist2(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / length2))
    qx, qy = x0 + t * dx, y0 + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def angle_in(a, arc):
    a0, a1 = arc[0] % 360, arc[1] % 360
    a %= 360
    return a0 <= a <= a1 if a0 <= a1 else (a >= a0 or a <= a1)


def T_circle(cx, cy, r):
    r2 = r * r
    return lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= r2


def T_ellipse(cx, cy, rx, ry):
    return lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1


def T_rect(x0, y0, w, h):
    return lambda x, y: x0 <= x < x0 + w and y0 <= y < y0 + h


def T_poly(pts):
    pts = list(pts)
    return lambda x, y: point_in_poly(x, y, pts)


def T_ring(cx, cy, ro, ri, arc=None):
    ro2, ri2 = ro * ro, ri * ri

    def test(x, y):
        d2 = (x - cx) ** 2 + (y - cy) ** 2
        if not ri2 <= d2 <= ro2:
            return False
        return arc is None or angle_in(math.degrees(math.atan2(y - cy, x - cx)), arc)
    return test


def T_line(x0, y0, x1, y1, width=1.0):
    w2 = (width / 2) ** 2
    return lambda x, y: seg_dist2(x, y, x0, y0, x1, y1) <= w2


def T_polyline(pts, width=1.0):
    w2 = (width / 2) ** 2
    segs = list(zip(pts, pts[1:]))
    return lambda x, y: any(seg_dist2(x, y, a[0], a[1], b[0], b[1]) <= w2 for a, b in segs)


def T_union(*tests):
    return lambda x, y: any(t(x, y) for t in tests)


def T_diff(a, b):
    return lambda x, y: a(x, y) and not b(x, y)


def T_inter(a, b):
    return lambda x, y: a(x, y) and b(x, y)


# ---------------------------------------------------------------------------
# Холст


class Canvas:
    def __init__(self, w: int, h: int, fill: str | None = None):
        self.w, self.h = w, h
        self.px: list[list[str | None]] = [[fill] * w for _ in range(h)]

    def put(self, x, y, c, under=False):
        if 0 <= x < self.w and 0 <= y < self.h and (not under or self.px[y][x] is None):
            self.px[y][x] = c

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else None

    def fill(self, test, c, density=None, under=False):
        """Залить фигуру цветом. density — доля пикселей (дизеринг), число или функция (x, y)."""
        for y in range(self.h):
            for x in range(self.w):
                fx, fy = x + 0.5, y + 0.5
                if not test(fx, fy):
                    continue
                if density is not None:
                    d = density(fx, fy) if callable(density) else density
                    if d <= bayer(x, y):
                        continue
                self.put(x, y, c, under)
        return self

    def erase(self, test):
        for y in range(self.h):
            for x in range(self.w):
                if test(x + 0.5, y + 0.5):
                    self.px[y][x] = None
        return self

    def shade(self, test, base, light=None, dark=None, lx=-1, ly=-1):
        """Залить фигуру с объёмом: светлая кромка со стороны света, тёмная — с обратной."""
        for y in range(self.h):
            for x in range(self.w):
                fx, fy = x + 0.5, y + 0.5
                if not test(fx, fy):
                    continue
                c = base
                if dark and not test(fx - lx, fy - ly):
                    c = dark
                elif light and not test(fx + lx, fy + ly):
                    c = light
                self.put(x, y, c)
        return self

    def outline(self, c, diagonal=False):
        """Обвести всё нарисованное контуром в 1 пиксель."""
        nbr = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        if diagonal:
            nbr += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        marks = [(x, y) for y in range(self.h) for x in range(self.w)
                 if self.px[y][x] is None and any(self.get(x + dx, y + dy) is not None for dx, dy in nbr)]
        for x, y in marks:
            self.px[y][x] = c
        return self

    def glow(self, cx, cy, r0, r1, c, strength=0.6, arc=None):
        """Свечение дизерингом: плотность падает от r0 к r1. Рисует только под уже нарисованным."""
        def dens(x, y):
            d = math.hypot(x - cx, y - cy)
            return strength * (1 - (d - r0) / (r1 - r0))
        return self.fill(T_ring(cx, cy, r1, r0, arc), c, density=dens, under=True)

    def pixels(self, pts, c):
        for x, y in pts:
            self.put(x, y, c)
        return self

    def hline(self, x0, x1, y, c, dash=None):
        for i, x in enumerate(range(x0, x1 + 1)):
            if dash is None or (i % (dash[0] + dash[1])) < dash[0]:
                self.put(x, y, c)
        return self

    def vline(self, x, y0, y1, c, dash=None):
        for i, y in enumerate(range(y0, y1 + 1)):
            if dash is None or (i % (dash[0] + dash[1])) < dash[0]:
                self.put(x, y, c)
        return self

    def bline(self, x0, y0, x1, y1, c):
        """Линия Брезенхэма толщиной 1 пиксель."""
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.put(x0, y0, c)
            if x0 == x1 and y0 == y1:
                return self
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def ascii(self, rows, mapping, ox=0, oy=0):
        """Нарисовать спрайт из текстовой картинки. Символ '.' — прозрачный."""
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch != "." and ch != " ":
                    self.put(ox + x, oy + y, mapping[ch])
        return self

    def blit(self, other: "Canvas", ox: int, oy: int):
        for y in range(other.h):
            for x in range(other.w):
                c = other.px[y][x]
                if c is not None:
                    self.put(ox + x, oy + y, c)
        return self

    def flipped(self) -> "Canvas":
        out = Canvas(self.w, self.h)
        out.px = [list(reversed(row)) for row in self.px]
        return out

    def count(self):
        return sum(1 for row in self.px for c in row if c is not None)


# ---------------------------------------------------------------------------
# Квантование RGB-буфера в палитру (для фонов)


def quantize(buf, names, spread=28.0):
    """Упорядоченный дизеринг произвольной палитры: к цвету добавляется порог Байера,
    затем выбирается ближайший цвет палитры."""
    cols = [(n, RGB[n]) for n in names]
    h, w = len(buf), len(buf[0])
    out = Canvas(w, h)
    for y in range(h):
        row = buf[y]
        for x in range(w):
            r, g, b = row[x]
            o = (bayer(x, y) - 0.5) * spread
            r, g, b = r + o, g + o, b + o
            best, bd = None, 1e18
            for name, (cr, cg, cb) in cols:
                d = (r - cr) ** 2 * 0.3 + (g - cg) ** 2 * 0.59 + (b - cb) ** 2 * 0.11
                if d < bd:
                    best, bd = name, d
            out.px[y][x] = best
    return out


def ramp_pick(x, y, t, ramp):
    """Выбрать цвет из упорядоченного ряда по значению t∈[0,1] с дизерингом между соседями."""
    t = max(0.0, min(1.0, t)) * (len(ramp) - 1)
    i = int(t)
    if i >= len(ramp) - 1:
        return ramp[-1]
    return ramp[i + 1] if (t - i) > bayer(x, y) else ramp[i]


# ---------------------------------------------------------------------------
# PNG


def png_bytes(canvas: Canvas, scale: int = 1) -> bytes:
    rows = []
    for y in range(canvas.h):
        line = bytearray()
        for c in canvas.px[y]:
            px = bytes((*RGB[c], 255)) if c is not None else b"\x00\x00\x00\x00"
            line += px * scale
        rows.extend([b"\x00" + bytes(line)] * scale)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", canvas.w * scale, canvas.h * scale, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
            + chunk(b"IEND", b""))


def save_png(canvas: Canvas, path, scale: int = 1):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes(canvas, scale))


# ---------------------------------------------------------------------------
# Пиксельный шрифт 3×5 (для подписей на превью)

FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100",
    "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
    "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    "_": "000000000000111", "-": "000000111000000", " ": "000000000000000", ".": "000000000000010",
    "×": "000101010101000",
}


def text(canvas: Canvas, s: str, x: int, y: int, c: str):
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for i, bit in enumerate(glyph):
            if bit == "1":
                canvas.put(x + i % 3, y + i // 3, c)
        x += 4
    return x
