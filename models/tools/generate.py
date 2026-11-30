#!/usr/bin/env python3
"""Сборка пиксельного набора «Lost Way Home».

    python3 models/tools/generate.py

Никаких зависимостей: нужен только Python 3.9+. Скрипт рисует все спрайты и фоны,
сохраняет PNG в родном разрешении и собирает manifest.json, palette.json,
галерею index.html, README.md, превью и два макета игрового экрана.
"""
from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from backgrounds import BACKGROUNDS  # noqa: E402
from pixel import PALETTE, Canvas, save_png, text  # noqa: E402
from sprites import CATEGORIES, REGISTRY  # noqa: E402

OUT = Path(__file__).resolve().parent.parent
GAME_W, GAME_H = 320, 180
ANIMATION_TAGS = ["spin", "pulse", "expand", "blink", "twinkle", "flicker", "drift", "chase"]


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
            if s.get("angle") == 0:
                s.pop("angle")
        out.append(s)
    return out


def build_all():
    canvases, entries = {}, []
    for name, desc, fn, tags in BACKGROUNDS:
        cv = fn()
        canvases[name] = cv
        entries.append({"id": name, "category": "backgrounds", "png": f"backgrounds/{name}.png",
                        "size": [cv.w, cv.h], "anchor": [0, 0], "harmful": False, "hitbox": None,
                        "tags": tags, "description": desc})
    names = [e["name"] for e in REGISTRY]
    dupes = {x for x in names if names.count(x) > 1}
    assert not dupes, f"повторяются имена: {dupes}"
    for e in REGISTRY:
        cv = e["fn"]()
        assert (cv.w, cv.h) == (e["w"], e["h"]), f"{e['name']}: размер {cv.w}×{cv.h}, ожидался {e['w']}×{e['h']}"
        assert cv.count() > 0, f"{e['name']}: пустой спрайт"
        canvases[e["name"]] = cv
        ax, ay = e["anchor"][0] * e["w"], e["anchor"][1] * e["h"]
        entries.append({"id": e["name"], "category": e["category"], "png": f"{e['category']}/{e['name']}.png",
                        "size": [e["w"], e["h"]], "anchor": [round(a, 4) for a in e["anchor"]],
                        "harmful": e["harmful"], "hitbox": finalize_hitbox(e["hitbox"], ax, ay),
                        "tags": e["tags"], "description": e["desc"]})
    return canvases, entries


# ---------------------------------------------------------------------------
# Превью и макеты


def contact_sheet(canvases, entries):
    cols, cell, label_h, pad = 18, 52, 8, 4
    sprites = [e for e in entries if e["category"] != "backgrounds"]
    blocks = []
    for cat in CATEGORIES:
        items = [e for e in sprites if e["category"] == cat]
        if items:
            blocks.append((cat, items))
    width = pad * 2 + cols * (cell + pad)
    height = pad
    for _, items in blocks:
        height += 12 + ((len(items) + cols - 1) // cols) * (cell + label_h + pad)
    sheet = Canvas(width, height, fill="night_1")
    y = pad
    for cat, items in blocks:
        text(sheet, f"{cat} - {len(items)}", pad, y + 2, "moon")
        y += 12
        for i, e in enumerate(items):
            cx, cy = pad + (i % cols) * (cell + pad), y + (i // cols) * (cell + label_h + pad)
            for yy in range(cy, cy + cell):
                for xx in range(cx, cx + cell):
                    sheet.px[yy][xx] = "night_2"
            cv = canvases[e["id"]]
            k = max(1, min(4, (cell - 4) // max(cv.w, cv.h)))
            if max(cv.w, cv.h) > cell - 4:
                cv = downsample(cv, (max(cv.w, cv.h) + cell - 5) // (cell - 4))
            ox, oy = cx + (cell - cv.w * k) // 2, cy + (cell - cv.h * k) // 2
            for yy in range(cv.h):
                for xx in range(cv.w):
                    c = cv.px[yy][xx]
                    if c is not None:
                        for dy in range(k):
                            for dx in range(k):
                                sheet.put(ox + xx * k + dx, oy + yy * k + dy, c)
            text(sheet, e["id"][:13], cx, cy + cell + 2, "moon_shade")
        y += ((len(items) + cols - 1) // cols) * (cell + label_h + pad)
    return sheet


def downsample(cv, f):
    out = Canvas((cv.w + f - 1) // f, (cv.h + f - 1) // f)
    for y in range(out.h):
        for x in range(out.w):
            out.px[y][x] = cv.get(x * f + f // 2, y * f + f // 2) or cv.get(x * f, y * f)
    return out


def backgrounds_sheet(canvases):
    names = [n for n, *_ in BACKGROUNDS if not n.startswith("fog_drift")]
    pad = 6
    sheet = Canvas(pad + 2 * (GAME_W + pad), pad + ((len(names) + 1) // 2) * (GAME_H + 12 + pad), fill="night_1")
    for i, n in enumerate(names):
        x, y = pad + (i % 2) * (GAME_W + pad), pad + (i // 2) * (GAME_H + 12 + pad)
        sheet.blit(canvases[n], x, y + 10)
        text(sheet, n, x, y + 2, "moon")
    return sheet


def place(screen, canvases, entries_by_id, sprite_id, x, y):
    cv = canvases[sprite_id]
    ax, ay = entries_by_id[sprite_id]["anchor"]
    screen.blit(cv, round(x - ax * cv.w), round(y - ay * cv.h))


def tile_x(screen, cv, y, x0=0, x1=GAME_W):
    for x in range(x0, x1, cv.w):
        screen.blit(cv, x, y)


def mockups(canvases, entries):
    by_id = {e["id"]: e for e in entries}
    put = lambda s, i, x, y: place(s, canvases, by_id, i, x, y)  # noqa: E731

    fog = Canvas(GAME_W, GAME_H)
    fog.blit(canvases["fog_field"], 0, 0)
    fog.blit(canvases["fog_drift_day"], 0, 0)
    tile_x(fog, canvases["laser_telegraph"], 30)
    tile_x(fog, canvases["laser_active"], 78, 0, 200)
    put(fog, "laser_emitter", 206, 86)
    put(fog, "bullet_ring", 250, 112)
    for x, y in [(130, 120), (150, 104), (170, 128), (118, 142), (300, 60)]:
        put(fog, "orb_small", x, y)
    put(fog, "orb_medium", 190, 150)
    put(fog, "car", 56, 170)
    put(fog, "warning_arrow", 300, 150)
    put(fog, "player_wisp", 96, 118)
    put(fog, "player_dash_trail", 90, 119)
    hud(fog, canvases)

    hall = Canvas(GAME_W, GAME_H)
    hall.blit(canvases["green_corridor"], 0, 0)
    put(hall, "shadow_walker", 132, 132)
    put(hall, "shadow_walker", 196, 126)
    put(hall, "spiral_arms", 160, 96)
    put(hall, "falling_lamp", 84, 46)
    put(hall, "pillar_telegraph", 252, 90)
    for x, y in [(60, 70), (230, 150), (270, 60)]:
        put(hall, "pellet_diamond", x, y)
    put(hall, "glass_shard_1", 100, 70)
    put(hall, "glass_shard_2", 112, 58)
    put(hall, "player_wisp", 70, 132)
    hud(hall, canvases)
    return fog, hall


def hud(screen, canvases):
    for i in range(3):
        screen.blit(canvases["health_pip_full" if i < 2 else "health_pip_empty"], 4 + i * 9, 4)
    screen.blit(canvases["progress_bar_frame"], 96, 4)
    fill = canvases["progress_bar_fill"]
    part = Canvas(fill.w, fill.h)
    for y in range(fill.h):
        for x in range(int(fill.w * 0.42)):
            part.px[y][x] = fill.px[y][x]
    screen.blit(part, 96, 4)
    screen.blit(canvases["map_pin"], 96 + int(128 * 0.42) - 6, 0)
    screen.blit(canvases["home_icon"], 226, 0)


# ---------------------------------------------------------------------------
# Галерея и README


def anim_class(tags):
    for t in ANIMATION_TAGS:
        if t in tags:
            return f"a-{t}"
    return ""


def build_gallery(entries):
    swatches = "".join(f'<span class="sw" title="{k}"><i style="background:{v}"></i>{k}</span>'
                       for k, v in PALETTE.items())
    sections = []
    for cat, (title, about) in CATEGORIES.items():
        items = [e for e in entries if e["category"] == cat]
        tiles = []
        for e in items:
            w, h = e["size"]
            if cat == "backgrounds":
                k = 2
            else:
                k = max(1, min(6, 120 // max(w, h)))
            badge = '<i class="bad">урон</i>' if e["harmful"] else '<i class="safe">без урона</i>'
            wide = " wide" if cat == "backgrounds" else ""
            tiles.append(
                f'<figure class="tile{wide}"><div class="stage"><img class="{anim_class(e["tags"])}" src="{e["png"]}" '
                f'width="{w * k}" height="{h * k}" alt="{e["id"]}" loading="lazy"></div>'
                f'<figcaption><b>{e["id"]}</b><span class="meta">{w}×{h} px · ×{k} · {badge}</span>'
                f'<span class="desc">{html.escape(e["description"])}</span></figcaption></figure>')
        sections.append(f'<section><h2>{title} <small>{len(items)}</small></h2><p>{about}</p>'
                        f'<div class="grid">{"".join(tiles)}</div></section>')
    total = len(entries)
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lost Way Home — пиксельные модели</title>
<style>
  :root {{ color-scheme: dark; --bg: {PALETTE["night_1"]}; --card: {PALETTE["night_2"]}; --line: {PALETTE["night_3"]};
          --text: #E6E9F0; --muted: #96A0B5; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--text); font: 15px/1.45 system-ui, sans-serif; }}
  header, section {{ max-width: 1280px; margin: 0 auto; padding: 22px 20px 0; }}
  h1 {{ margin: 6px 0 4px; font-size: 28px; letter-spacing: .5px; }}
  h2 {{ margin: 26px 0 2px; font-size: 21px; }}
  h2 small {{ color: var(--muted); font-weight: 400; font-size: 15px; }}
  p {{ color: var(--muted); margin: 4px 0 14px; }}
  img, .mock {{ image-rendering: pixelated; }}
  .mocks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 12px; margin: 14px 0 6px; }}
  .mock {{ width: 100%; border-radius: 8px; border: 1px solid var(--line); }}
  .controls {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 12px 0; align-items: center; color: var(--muted); }}
  button {{ background: var(--card); color: var(--text); border: 1px solid var(--line); border-radius: 8px;
           padding: 6px 12px; font: inherit; cursor: pointer; }}
  button.on {{ border-color: {PALETTE["player"]}; }}
  .palette {{ display: flex; flex-wrap: wrap; gap: 4px; }}
  .sw {{ font-size: 0; }} .sw i {{ width: 18px; height: 18px; display: inline-block; border-radius: 3px; border: 1px solid #fff2; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 10px; }}
  .tile {{ margin: 0; background: var(--card); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }}
  .tile.wide {{ grid-column: span 4; }}
  @media (max-width: 760px) {{ .tile.wide {{ grid-column: span 2; }} }}
  .stage {{ min-height: 140px; display: grid; place-items: center; padding: 10px; overflow: hidden;
           background-size: cover; background-position: center; image-rendering: pixelated; }}
  .wide .stage img {{ max-width: 100%; height: auto; }}
  body.bg-fog .tile:not(.wide) .stage {{ background-image: url(backgrounds/fog_field.png); }}
  body.bg-night .tile:not(.wide) .stage {{ background-image: url(backgrounds/fog_field_night.png); }}
  body.bg-hall .tile:not(.wide) .stage {{ background-image: url(backgrounds/green_corridor.png); }}
  figcaption {{ padding: 8px 10px 10px; border-top: 1px solid var(--line); display: grid; gap: 2px; }}
  figcaption b {{ font: 600 13px ui-monospace, monospace; }}
  .meta {{ font-size: 12px; color: var(--muted); }}
  .desc {{ font-size: 12.5px; color: #c6cbe0; }}
  .bad {{ color: {PALETTE["hazard_hot"]}; font-style: normal; }}
  .safe {{ color: {PALETTE["player"]}; font-style: normal; }}
  footer {{ max-width: 1280px; margin: 30px auto; padding: 0 20px 40px; color: var(--muted); font-size: 13px; }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  @keyframes pulse {{ 0%, 100% {{ transform: scale(1); }} 15% {{ transform: scale(1.15); }} 45% {{ transform: scale(1); }} }}
  @keyframes expand {{ 0% {{ transform: scale(.25); opacity: 1; }} 100% {{ transform: scale(1); opacity: 0; }} }}
  @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: .25; }} }}
  @keyframes twinkle {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .45; }} }}
  @keyframes flicker {{ 0%, 70%, 100% {{ opacity: 1; }} 75% {{ opacity: .55; }} 85% {{ opacity: .9; }} }}
  @keyframes drift {{ 0%, 100% {{ transform: translateX(-6%); }} 50% {{ transform: translateX(6%); }} }}
  @keyframes chase {{ 0%, 100% {{ transform: translateX(-5%); }} 50% {{ transform: translateX(5%); }} }}
  .a-spin {{ animation: spin 2.4s steps(16) infinite; }}
  .a-pulse {{ animation: pulse .6s steps(4) infinite; }}
  .a-expand {{ animation: expand 1.2s steps(10) infinite; }}
  .a-blink {{ animation: blink .6s steps(1) infinite; }}
  .a-twinkle {{ animation: twinkle 2.4s steps(6) infinite; }}
  .a-flicker {{ animation: flicker 1.3s steps(1) infinite; }}
  .a-drift {{ animation: drift 6s steps(24) infinite; }}
  .a-chase {{ animation: chase 2s steps(8) infinite; }}
  body.paused img {{ animation-play-state: paused; }}
</style>
</head>
<body>
<header>
  <h1>Lost Way Home — пиксельные модели</h1>
  <p>{total} моделей в PNG: фоны 320×180 и спрайты в общей палитре. Красно-оранжевое наносит урон,
  жёлтый огонёк — игрок. Картинки увеличены целым множителем без сглаживания, как в игре.</p>
  <div class="mocks">
    <img class="mock" src="mockup_fog.png" alt="Макет: туманная дорога">
    <img class="mock" src="mockup_corridor.png" alt="Макет: зелёный коридор">
  </div>
  <div class="controls">
    <button onclick="document.body.classList.toggle('paused')">Пауза / запуск анимации</button>
    Фон под спрайтами:
    <button data-bg="" class="on">тёмный</button>
    <button data-bg="bg-fog">туман</button>
    <button data-bg="bg-night">ночь</button>
    <button data-bg="bg-hall">коридор</button>
  </div>
  <div class="palette">{swatches}</div>
</header>
{"".join(sections)}
<footer>Собрано скриптом <code>models/tools/generate.py</code> (чистый Python, без зависимостей).
Размеры, точки привязки и хитбоксы — в <code>manifest.json</code>.</footer>
<script>
  document.querySelectorAll("[data-bg]").forEach((b) => b.onclick = () => {{
    document.body.classList.remove("bg-fog", "bg-night", "bg-hall");
    if (b.dataset.bg) document.body.classList.add(b.dataset.bg);
    document.querySelectorAll("[data-bg]").forEach((x) => x.classList.toggle("on", x === b));
  }});
</script>
</body>
</html>
"""


README_HEAD = """# Lost Way Home — пиксельные модели

Набор пиксельной графики для ритм-игры с уворотами «Lost Way Home»: огонёк ищет дорогу домой
через туманную дорогу и тёмный коридор, а вокруг в такт музыке бьют атаки.

![Макет: туманная дорога](mockup_fog.png)
![Макет: зелёный коридор](mockup_corridor.png)

Открой `index.html` в браузере: там галерея с анимацией, описанием и переключателем фона под спрайтами.

## Стиль

- **Разрешение игры 320×180.** Фоны сделаны ровно под него. Экран увеличивай целым множителем
  без сглаживания: ×4 → 1280×720, ×6 → 1920×1080.
- **Общая палитра** (`palette.json`, {colors} цветов). Полутона сделаны дизерингом, прозрачность — только
  «есть пиксель / нет пикселя».
- **Цвет = смысл.** Красно-оранжевое с тёмно-красным контуром наносит урон. Жёлтый огонёк — игрок.
  Бирюзовое — интерфейс. Луна, туман, коридор, дома и фонари — фон и декор.
- **Предупреждение → удар.** У атак есть пары `*_telegraph` / `*_active`. Предупреждение безопасно:
  покажи его за 1–2 такта, потом замени на активную версию.

## Что внутри

| Папка | Что там |
|---|---|
{folders}
| `manifest.json` | все модели: файл, размер, точка привязки, хитбокс, теги, описание |
| `palette.json` | палитра |
| `index.html` | галерея |
| `preview_sprites.png`, `preview_backgrounds.png` | превью всего набора |
| `mockup_fog.png`, `mockup_corridor.png` | макеты игрового экрана |
| `tools/` | генератор: `generate.py`, `pixel.py` (движок), `sprites.py`, `backgrounds.py` |

Всего моделей: **{total}**.

## Правила набора

- **Точка привязки (`anchor`)** — центр картинки, если в манифесте не сказано другое. Вокруг неё вращают.
  У фонов привязка — левый верхний угол. У предметов, которые стоят на земле (фонари, дома, тени), — низ по центру.
  У конусов и фар — вершина слева.
- **Направление.** Модели с тегом `directional` смотрят вправо, по оси +X. Чтобы пуля летела под углом,
  поверни спрайт на этот угол (для пиксель-арта лучше шагами по 45° или 90°).
- **Растяжение.** Модели с тегами `stretch-x` / `stretch-y` можно тянуть или повторять плиткой.
  `tile-x` и `tile` — бесшовные.
- **Хитбоксы** в `manifest.json` заданы в пикселях относительно точки привязки:
  `circle` (r), `rect` (w, h, angle), `ring` (r, thickness, arc), `sector` (конус), `poly`, `polyline`.
  Хитбокс обычно меньше картинки — так честнее для игрока.
- **Анимация.** `green_corridor` + `green_corridor_flicker` + `green_corridor_dark` — кадры мигающего света.
  `fog_drift_*` — прозрачный туман: медленно сдвигай его по горизонтали поверх сцены.

## Как пересобрать

```bash
python3 models/tools/generate.py
```

Нужен только Python 3.9+, без библиотек. Цвета — в `PALETTE` в `tools/pixel.py`, спрайты — в `tools/sprites.py`,
фоны — в `tools/backgrounds.py`.

## Пример: pygame

```python
import json
import pygame

SCALE = 4  # 320×180 → 1280×720
pygame.init()
window = pygame.display.set_mode((320 * SCALE, 180 * SCALE))
screen = pygame.Surface((320, 180))  # рисуем в родном разрешении
manifest = json.load(open("models/manifest.json", encoding="utf-8"))
img = {{m["id"]: pygame.image.load("models/" + m["png"]).convert_alpha() for m in manifest["models"]}}


def draw(sprite_id, x, y, angle=0):
    image = pygame.transform.rotate(img[sprite_id], -angle) if angle else img[sprite_id]
    screen.blit(image, image.get_rect(center=(round(x), round(y))))


screen.blit(img["fog_field"], (0, 0))
draw("player_wisp", 100, 120)
draw("orb_medium", 200, 90)
draw("laser_active", 160, 40)
window.blit(pygame.transform.scale(screen, window.get_size()), (0, 0))
pygame.display.flip()
```

## Список моделей
"""


def build_readme(entries):
    folders = "\n".join(f"| `{cat}/` | {title}: {about} |" for cat, (title, about) in CATEGORIES.items())
    out = [README_HEAD.format(folders=folders, total=len(entries), colors=len(PALETTE))]
    for cat, (title, _) in CATEGORIES.items():
        out.append(f"\n### {title}\n\n| Модель | Размер | Урон | Описание |\n|---|---|---|---|")
        for e in entries:
            if e["category"] == cat:
                out.append(f"| [`{e['id']}`]({e['png']}) | {e['size'][0]}×{e['size'][1]} | "
                           f"{'да' if e['harmful'] else '—'} | {e['description']} |")
    return "\n".join(out) + "\n"


def main():
    for old in ["png", "preview.png", "tools/render_png.mjs", *CATEGORIES]:
        p = OUT / old
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()

    canvases, entries = build_all()
    for e in entries:
        save_png(canvases[e["id"]], OUT / e["png"])

    manifest = {
        "version": 2,
        "game": "Lost Way Home",
        "resolution": [GAME_W, GAME_H],
        "conventions": {
            "anchor": "доля ширины и высоты; по умолчанию центр [0.5, 0.5], у фонов [0, 0]",
            "direction": "направленные модели смотрят вправо (+X)",
            "hitbox_units": "пиксели относительно точки привязки",
            "harmful": "true — касание наносит урон игроку",
            "scaling": "увеличивать целым множителем без сглаживания (nearest neighbor)",
        },
        "categories": {k: {"title": v[0], "description": v[1]} for k, v in CATEGORIES.items()},
        "models": entries,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "palette.json").write_text(json.dumps(PALETTE, indent=2) + "\n", encoding="utf-8")
    (OUT / "index.html").write_text(build_gallery(entries), encoding="utf-8")
    (OUT / "README.md").write_text(build_readme(entries), encoding="utf-8")

    save_png(contact_sheet(canvases, entries), OUT / "preview_sprites.png", scale=2)
    save_png(backgrounds_sheet(canvases), OUT / "preview_backgrounds.png", scale=2)
    fog, hall = mockups(canvases, entries)
    save_png(fog, OUT / "mockup_fog.png", scale=4)
    save_png(hall, OUT / "mockup_corridor.png", scale=4)

    by_cat = {c: sum(1 for e in entries if e["category"] == c) for c in CATEGORIES}
    print(f"Готово: {len(entries)} моделей — " + ", ".join(f"{c}: {k}" for c, k in by_cat.items()))


if __name__ == "__main__":
    main()
