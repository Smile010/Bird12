# Lost Way Home — пиксельные модели

Набор пиксельной графики для ритм-игры с уворотами «Lost Way Home»: огонёк ищет дорогу домой
через туманную дорогу и тёмный коридор, а вокруг в такт музыке бьют атаки.

![Макет: туманная дорога](mockup_fog.png)
![Макет: зелёный коридор](mockup_corridor.png)

Открой `index.html` в браузере: там галерея с анимацией, описанием и переключателем фона под спрайтами.

## Стиль

- **Разрешение игры 320×180.** Фоны сделаны ровно под него. Экран увеличивай целым множителем
  без сглаживания: ×4 → 1280×720, ×6 → 1920×1080.
- **Общая палитра** (`palette.json`, 74 цветов). Полутона сделаны дизерингом, прозрачность — только
  «есть пиксель / нет пикселя».
- **Цвет = смысл.** Красно-оранжевое с тёмно-красным контуром наносит урон. Жёлтый огонёк — игрок.
  Бирюзовое — интерфейс. Луна, туман, коридор, дома и фонари — фон и декор.
- **Предупреждение → удар.** У атак есть пары `*_telegraph` / `*_active`. Предупреждение безопасно:
  покажи его за 1–2 такта, потом замени на активную версию.

## Что внутри

| Папка | Что там |
|---|---|
| `backgrounds/` | Фоны: Сцены 320×180 по мотивам фото: туманная дорога днём и ночью, зелёный коридор. |
| `celestial/` | Луна и небо: Луна во всех фазах, опасная луна, лунный серп, затмение, звёзды, метеоры. |
| `particles/` | Частицы — маленькие атаки: Пули, осколки, ноты, полумесяцы, стекло. Летят пачками. |
| `attacks/` | Атаки: Лазеры, стены, шипы, волны, взрывы, машина, фары, лампы. Многие — парой «предупреждение → удар». |
| `bosses/` | Боссы: Ядра, оболочки, руки, лунный босс, тени-преследователи, фонарь и табличка выхода. |
| `player/` | Игрок: Огонёк, фигуры, цвета для кооператива, состояния: урон, щит, призрак, рывок. |
| `props/` | Окружение: Фонари, дома, скамейка, забор, деревья в тумане, шкафчики, двери, таблички. |
| `fx/` | Эффекты: Свечения, вспышки, искры, клочья тумана, дождь. Урона не наносят. |
| `ui/` | Интерфейс: Здоровье, такт, прогресс, дом-цель, ключ, метки на карте. |
| `manifest.json` | все модели: файл, размер, точка привязки, хитбокс, теги, описание |
| `palette.json` | палитра |
| `index.html` | галерея |
| `preview_sprites.png`, `preview_backgrounds.png` | превью всего набора |
| `mockup_fog.png`, `mockup_corridor.png` | макеты игрового экрана |
| `tools/` | генератор: `generate.py`, `pixel.py` (движок), `sprites.py`, `backgrounds.py` |

Всего моделей: **188**.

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
img = {m["id"]: pygame.image.load("models/" + m["png"]).convert_alpha() for m in manifest["models"]}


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


### Фоны

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`fog_field`](backgrounds/fog_field.png) | 320×180 | — | Туманное утро у дороги: асфальт с трещинами, бордюр, трава, силуэты домов и деревьев в дымке. |
| [`fog_field_night`](backgrounds/fog_field_night.png) | 320×180 | — | Та же дорога ночью: фонари в тумане, луна за дымкой, светятся далёкие окна. |
| [`green_corridor`](backgrounds/green_corridor.png) | 320×180 | — | Зелёный коридор: шкафчики, кирпичная стена, лампы, глянцевый пол, двери с табличкой выхода. |
| [`green_corridor_flicker`](backgrounds/green_corridor_flicker.png) | 320×180 | — | Кадр мигания: часть ламп погасла. Чередуй с green_corridor. |
| [`green_corridor_dark`](backgrounds/green_corridor_dark.png) | 320×180 | — | Свет выключен: горят только табличка выхода и свет за дверью. |
| [`fog_drift_day`](backgrounds/fog_drift_day.png) | 320×180 | — | Прозрачный слой тумана для дневной сцены. Бесшовный по горизонтали — двигай медленно. |
| [`fog_drift_night`](backgrounds/fog_drift_night.png) | 320×180 | — | Прозрачный слой тумана для ночной сцены. Бесшовный по горизонтали. |

### Луна и небо

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`moon_full`](celestial/moon_full.png) | 64×64 | — | Полная луна с кратерами и ореолом. Фон ночных уровней. |
| [`moon_gibbous`](celestial/moon_gibbous.png) | 64×64 | — | Почти полная луна. |
| [`moon_half`](celestial/moon_half.png) | 64×64 | — | Половина луны. |
| [`moon_crescent`](celestial/moon_crescent.png) | 64×64 | — | Лунный серп. |
| [`moon_thin_crescent`](celestial/moon_thin_crescent.png) | 64×64 | — | Тонкий молодой месяц. |
| [`moon_hazard`](celestial/moon_hazard.png) | 64×64 | да | Раскалённая луна с трещинами: катится или падает как крупная атака. |
| [`moon_sickle`](celestial/moon_sickle.png) | 64×64 | да | Опасный лунный серп: вращается и летит через арену. |
| [`moon_eclipse`](celestial/moon_eclipse.png) | 64×64 | — | Затмение: тёмный диск с огненной короной. Фон для фазы босса. |
| [`moon_fragment_1`](celestial/moon_fragment_1.png) | 24×24 | — | Обломок разбитой луны (декор после взрыва). |
| [`moon_fragment_2`](celestial/moon_fragment_2.png) | 24×24 | — | Обломок разбитой луны (декор после взрыва). |
| [`moon_fragment_3`](celestial/moon_fragment_3.png) | 24×24 | — | Обломок разбитой луны (декор после взрыва). |
| [`star_tiny`](celestial/star_tiny.png) | 3×3 | — | Крошечная звезда для фона. |
| [`star_small`](celestial/star_small.png) | 5×5 | — | Маленькая звезда. |
| [`star_4point`](celestial/star_4point.png) | 9×9 | — | Звезда-блик с четырьмя лучами. |
| [`falling_star`](celestial/falling_star.png) | 48×16 | да | Падающая звезда, летит вправо. Опасна голова. |
| [`meteor_1`](celestial/meteor_1.png) | 24×24 | да | Раскалённый метеор: падает и вращается. |
| [`meteor_2`](celestial/meteor_2.png) | 24×24 | да | Раскалённый метеор: падает и вращается. |
| [`meteor_3`](celestial/meteor_3.png) | 24×24 | да | Раскалённый метеор: падает и вращается. |

### Частицы — маленькие атаки

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`orb_small`](particles/orb_small.png) | 8×8 | да | Маленькая пуля — основной снаряд. |
| [`orb_medium`](particles/orb_medium.png) | 16×16 | да | Средняя пуля. |
| [`orb_large`](particles/orb_large.png) | 32×32 | да | Крупный шар: при ударе распадается на мелкие пули. |
| [`pellet_round`](particles/pellet_round.png) | 8×8 | да | Круглая «твёрдая» пуля. |
| [`pellet_square`](particles/pellet_square.png) | 8×8 | да | Квадратная пуля. |
| [`pellet_diamond`](particles/pellet_diamond.png) | 8×8 | да | Ромбовидная пуля. |
| [`pellet_triangle`](particles/pellet_triangle.png) | 8×8 | да | Треугольная пуля, остриё по направлению полёта. |
| [`pellet_hex`](particles/pellet_hex.png) | 8×8 | да | Шестиугольная пуля. |
| [`spark`](particles/spark.png) | 7×7 | да | Искра: крошечный быстрый снаряд. |
| [`shard_1`](particles/shard_1.png) | 12×12 | да | Острый осколок, летит остриём вперёд. |
| [`shard_2`](particles/shard_2.png) | 12×12 | да | Острый осколок, летит остриём вперёд. |
| [`shard_3`](particles/shard_3.png) | 12×12 | да | Острый осколок, летит остриём вперёд. |
| [`needle`](particles/needle.png) | 16×5 | да | Игла: длинный тонкий снаряд для быстрых очередей. |
| [`ring_bullet`](particles/ring_bullet.png) | 12×12 | да | Пуля-кольцо. |
| [`star_bullet`](particles/star_bullet.png) | 12×12 | да | Звезда-пуля, вращается в полёте. |
| [`arrow_bullet`](particles/arrow_bullet.png) | 12×12 | да | Стрела-пуля. |
| [`plus_bullet`](particles/plus_bullet.png) | 9×9 | да | Пуля-крестик. |
| [`note_bullet`](particles/note_bullet.png) | 12×12 | да | Пуля-нота: летит в ритм музыки. |
| [`double_note_bullet`](particles/double_note_bullet.png) | 16×14 | да | Двойная нота (две восьмые). |
| [`crescent_bullet`](particles/crescent_bullet.png) | 12×12 | да | Пуля-полумесяц, выпуклой стороной вперёд. |
| [`streak`](particles/streak.png) | 16×5 | да | Светящийся росчерк — быстрая пуля с хвостом. |
| [`bubble`](particles/bubble.png) | 12×12 | да | Пузырь-пуля. |
| [`glass_shard_1`](particles/glass_shard_1.png) | 10×10 | да | Осколок разбитого стекла (из окон и ламп коридора). |
| [`glass_shard_2`](particles/glass_shard_2.png) | 10×10 | да | Осколок разбитого стекла (из окон и ламп коридора). |
| [`static_pixel`](particles/static_pixel.png) | 6×6 | да | Сбой-помеха: пиксельный глюк, летит рывками. |
| [`debris_1`](particles/debris_1.png) | 6×6 | — | Обломок после взрыва (без урона). |
| [`debris_2`](particles/debris_2.png) | 6×6 | — | Обломок после взрыва (без урона). |
| [`debris_3`](particles/debris_3.png) | 6×6 | — | Обломок после взрыва (без урона). |
| [`debris_4`](particles/debris_4.png) | 6×6 | — | Обломок после взрыва (без урона). |

### Атаки

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`laser_telegraph`](attacks/laser_telegraph.png) | 128×16 | — | Предупреждение о лазере: пунктир там, где через такт ударит луч. |
| [`laser_active`](attacks/laser_active.png) | 128×16 | да | Лазерный луч. Тянется по ширине. |
| [`laser_thick_telegraph`](attacks/laser_thick_telegraph.png) | 128×48 | — | Предупреждение о толстом лазере. |
| [`laser_thick_active`](attacks/laser_thick_active.png) | 128×48 | да | Толстый лазер на треть экрана. |
| [`laser_emitter`](attacks/laser_emitter.png) | 24×24 | да | Излучатель лазера: стоит в начале луча и крутится перед выстрелом. |
| [`cross_laser_telegraph`](attacks/cross_laser_telegraph.png) | 128×128 | — | Предупреждение о лазерном кресте. |
| [`cross_laser_active`](attacks/cross_laser_active.png) | 128×128 | да | Лазерный крест со вспышкой в центре. Часто вращается. |
| [`pillar_telegraph`](attacks/pillar_telegraph.png) | 32×128 | — | Предупреждение о колонне. |
| [`pillar_active`](attacks/pillar_active.png) | 32×128 | да | Сплошная колонна-стена. Тянется по высоте. |
| [`wall_block`](attacks/wall_block.png) | 32×32 | да | Блок-стена: из таких собирают коридоры и лабиринты. |
| [`falling_block_telegraph`](attacks/falling_block_telegraph.png) | 32×32 | — | Предупреждение: сюда упадёт блок. |
| [`falling_block`](attacks/falling_block.png) | 32×32 | да | Падающий ящик с крестовиной. |
| [`spike_single`](attacks/spike_single.png) | 16×16 | да | Шип остриём вверх. |
| [`spike_row`](attacks/spike_row.png) | 128×16 | да | Ряд шипов: пол или потолок арены. |
| [`spike_ball`](attacks/spike_ball.png) | 32×32 | да | Шипастый шар. |
| [`saw_blade`](attacks/saw_blade.png) | 32×32 | да | Циркулярная пила. Быстро вращается. |
| [`shockwave_ring`](attacks/shockwave_ring.png) | 64×64 | да | Ударная волна: кольцо расширяется от центра. |
| [`shockwave_thin`](attacks/shockwave_thin.png) | 64×64 | да | Тонкая ударная волна. |
| [`ring_gap`](attacks/ring_gap.png) | 64×64 | да | Кольцо с проходом: проскочи в щель. Вращается. |
| [`pulse_telegraph`](attacks/pulse_telegraph.png) | 64×64 | — | Предупреждение о круговом взрыве. |
| [`pulse_active`](attacks/pulse_active.png) | 64×64 | да | Круговой взрыв на месте предупреждения. |
| [`bomb_core`](attacks/bomb_core.png) | 24×24 | да | Бомба: пульсирует несколько тактов и взрывается пулями. |
| [`bomb_armed`](attacks/bomb_armed.png) | 32×32 | да | Взведённая бомба с пунктиром радиуса взрыва. |
| [`explosion_burst`](attacks/explosion_burst.png) | 64×64 | да | Вспышка взрыва (1–2 кадра после бомбы). |
| [`shrapnel_ring`](attacks/shrapnel_ring.png) | 64×64 | да | Кольцо осколков, разлетающихся от центра. |
| [`rotating_bar`](attacks/rotating_bar.png) | 128×16 | да | Вращающаяся балка с осью в центре. |
| [`spinner_cross`](attacks/spinner_cross.png) | 64×64 | да | Крестовина из двух балок: вращается в центре арены. |
| [`spinner_tri`](attacks/spinner_tri.png) | 64×64 | да | Трёхлопастная вертушка. |
| [`homing_missile`](attacks/homing_missile.png) | 24×12 | да | Самонаводящаяся ракета. |
| [`wave_band`](attacks/wave_band.png) | 128×32 | да | Волна-лента, ползёт по экрану. |
| [`zigzag_beam`](attacks/zigzag_beam.png) | 128×24 | да | Зигзаг-молния. |
| [`spiral_arms`](attacks/spiral_arms.png) | 64×64 | да | Трёхрукавная спираль из пуль (вращающийся узор). |
| [`bullet_ring`](attacks/bullet_ring.png) | 64×64 | да | Кольцо из 16 пуль — залп во все стороны. |
| [`bullet_fan`](attacks/bullet_fan.png) | 64×64 | да | Веер пуль из точки слева (точка привязки — источник залпа). |
| [`cone_telegraph`](attacks/cone_telegraph.png) | 128×128 | — | Предупреждение о конусе 60°. Привязка — вершина слева. |
| [`cone_active`](attacks/cone_active.png) | 128×128 | да | Конусный удар-выдох на 60°. Привязка — вершина слева. |
| [`grid_cell_telegraph`](attacks/grid_cell_telegraph.png) | 16×16 | — | Клетка пола перед ударом (атаки по сетке). |
| [`grid_cell_active`](attacks/grid_cell_active.png) | 16×16 | да | Клетка пола, которая бьёт. Ставится вплотную к соседним. |
| [`beat_square`](attacks/beat_square.png) | 32×32 | да | Квадрат, который пульсирует строго в такт. |
| [`crusher`](attacks/crusher.png) | 64×32 | да | Пресс с зубьями: опускается сверху и давит. |
| [`shuriken`](attacks/shuriken.png) | 24×24 | да | Сюрикен-вертушка. |
| [`orbit_shards`](attacks/orbit_shards.png) | 64×64 | да | Восемь осколков на орбите вокруг босса или игрока. |
| [`warning_sign`](attacks/warning_sign.png) | 32×32 | — | Знак «!» перед опасной атакой. |
| [`warning_arrow`](attacks/warning_arrow.png) | 32×32 | — | Стрелка у края экрана: оттуда прилетит атака. |
| [`snake_head`](attacks/snake_head.png) | 16×16 | да | Голова змейки: за ней тянется цепочка сегментов. |
| [`snake_segment`](attacks/snake_segment.png) | 12×12 | да | Сегмент тела змейки. |
| [`snake_tail`](attacks/snake_tail.png) | 12×12 | да | Хвост змейки (смотрит назад, влево). |
| [`car`](attacks/car.png) | 48×20 | да | Машина на дороге: проносится через экран в тумане. Едет вправо. |
| [`headlights_telegraph`](attacks/headlights_telegraph.png) | 128×48 | — | Предупреждение: сейчас из тумана ударят фары. Привязка — слева. |
| [`headlights_active`](attacks/headlights_active.png) | 128×48 | да | Слепящий свет фар: два луча из тумана. Привязка — слева. |
| [`falling_lamp`](attacks/falling_lamp.png) | 32×8 | да | Сорвавшаяся лампа дневного света: падает с потолка коридора. |
| [`locker_slam`](attacks/locker_slam.png) | 16×40 | да | Дверца шкафчика, которая захлопывается на игроке. |
| [`road_crack_telegraph`](attacks/road_crack_telegraph.png) | 64×16 | — | Трещина в асфальте перед прорывом. |
| [`road_crack_active`](attacks/road_crack_active.png) | 64×16 | да | Трещина раскрылась: из неё бьёт огонь. |
| [`sign_no_entry`](attacks/sign_no_entry.png) | 24×24 | да | Сорванный знак «въезд запрещён»: крутится и летит. |
| [`traffic_cone`](attacks/traffic_cone.png) | 12×16 | да | Дорожный конус-препятствие. |

### Боссы

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`boss_core_hex`](bosses/boss_core_hex.png) | 64×64 | да | Ядро босса из вложенных шестиугольников. |
| [`boss_core_rings`](bosses/boss_core_rings.png) | 64×64 | да | Ядро в кольцах с разрывами. Кольца вращай в разные стороны. |
| [`boss_shell_arc`](bosses/boss_shell_arc.png) | 64×64 | да | Сегмент брони (90°): четыре копии с поворотом — оболочка вокруг ядра. |
| [`boss_crown`](bosses/boss_crown.png) | 64×32 | да | Корона из шипов — сверху на ядре босса. |
| [`boss_arm`](bosses/boss_arm.png) | 96×16 | да | Рука-клинок босса. Привязка — сустав слева. |
| [`boss_lunar`](bosses/boss_lunar.png) | 64×64 | да | Лунный босс: огромный огненный серп со свитой из пуль. |
| [`boss_minion_diamond`](bosses/boss_minion_diamond.png) | 16×16 | да | Приспешник-ромб. |
| [`boss_minion_tri`](bosses/boss_minion_tri.png) | 16×16 | да | Приспешник-треугольник, летит остриём вперёд. |
| [`boss_minion_square`](bosses/boss_minion_square.png) | 16×16 | да | Приспешник-квадрат с крестом. |
| [`shadow_walker`](bosses/shadow_walker.png) | 16×32 | да | Тень-преследователь: идёт за игроком, глаза светятся красным. |
| [`boss_shadow`](bosses/boss_shadow.png) | 48×64 | да | Большая тень: босс тумана с горящими глазами и рваным низом. |
| [`boss_streetlight`](bosses/boss_streetlight.png) | 32×96 | да | Фонарь-босс: голова горит красным глазом и стреляет светом. |
| [`boss_exit_sign`](bosses/boss_exit_sign.png) | 64×32 | да | Табличка «выход», сошедшая с ума: убегает и стреляет стрелками. |

### Игрок

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`player_wisp`](player/player_wisp.png) | 12×12 | — | Игрок-огонёк: маленький свет, который ищет дорогу домой. Основной вариант. |
| [`player_lantern`](player/player_lantern.png) | 12×14 | — | Игрок-фонарик: другой вариант главного героя. |
| [`player_square`](player/player_square.png) | 12×12 | — | Игрок-квадрат. |
| [`player_circle`](player/player_circle.png) | 12×12 | — | Игрок-круг. |
| [`player_triangle`](player/player_triangle.png) | 12×12 | — | Игрок-треугольник. |
| [`player_diamond`](player/player_diamond.png) | 12×12 | — | Игрок-ромб. |
| [`player_hex`](player/player_hex.png) | 12×12 | — | Игрок-шестиугольник. |
| [`player_wisp_violet`](player/player_wisp_violet.png) | 12×12 | — | Огонёк для кооператива: фиолетовый. |
| [`player_wisp_blue`](player/player_wisp_blue.png) | 12×12 | — | Огонёк для кооператива: синий. |
| [`player_wisp_mint`](player/player_wisp_mint.png) | 12×12 | — | Огонёк для кооператива: мятный. |
| [`player_hurt`](player/player_hurt.png) | 12×12 | — | Кадр получения урона: белая вспышка. |
| [`player_shield`](player/player_shield.png) | 20×20 | — | Огонёк под щитом. |
| [`player_ghost`](player/player_ghost.png) | 12×12 | — | Призрак: неуязвимость после урона или возрождение. |
| [`player_dash_trail`](player/player_dash_trail.png) | 32×12 | — | След рывка. Привязка — правый край, ставится позади игрока. |
| [`player_fragment_1`](player/player_fragment_1.png) | 4×4 | — | Искорка игрока при «смерти» (разлетаются в стороны). |
| [`player_fragment_2`](player/player_fragment_2.png) | 4×4 | — | Искорка игрока при «смерти» (разлетаются в стороны). |
| [`player_fragment_3`](player/player_fragment_3.png) | 4×4 | — | Искорка игрока при «смерти» (разлетаются в стороны). |
| [`player_fragment_4`](player/player_fragment_4.png) | 4×4 | — | Искорка игрока при «смерти» (разлетаются в стороны). |

### Окружение

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`street_lamp`](props/street_lamp.png) | 16×64 | — | Уличный фонарь (выключен). Привязка — низ столба. |
| [`street_lamp_lit`](props/street_lamp_lit.png) | 48×64 | — | Горящий фонарь с конусом света в тумане. Привязка — низ столба. |
| [`house_home`](props/house_home.png) | 48×28 | — | Дом с горящими окнами — цель уровня, «дорога домой». Привязка — низ. |
| [`house_dark`](props/house_dark.png) | 48×28 | — | Тёмный чужой дом по дороге. Привязка — низ. |
| [`bench`](props/bench.png) | 32×16 | — | Скамейка у дороги. Привязка — низ. |
| [`fence`](props/fence.png) | 32×16 | — | Секция забора. Бесшовно повторяется по горизонтали. |
| [`tree_fog`](props/tree_fog.png) | 48×64 | — | Силуэт дерева в тумане (для дневной сцены). Привязка — низ. |
| [`building_fog`](props/building_fog.png) | 64×48 | — | Силуэт здания в тумане. Привязка — низ. |
| [`road_sign_home`](props/road_sign_home.png) | 16×32 | — | Указатель «домой» со стрелкой. Привязка — низ. |
| [`locker`](props/locker.png) | 16×40 | — | Шкафчик коридора. Привязка — низ. |
| [`locker_open`](props/locker_open.png) | 16×40 | — | Открытый шкафчик. Привязка — низ. |
| [`double_door`](props/double_door.png) | 48×64 | — | Стеклянные двери в красной раме — выход из коридора. Привязка — низ. |
| [`exit_sign`](props/exit_sign.png) | 16×8 | — | Табличка выхода со стрелкой. |
| [`ceiling_lamp`](props/ceiling_lamp.png) | 32×8 | — | Потолочная лампа дневного света. |
| [`fire_extinguisher`](props/fire_extinguisher.png) | 8×16 | — | Огнетушитель на стене коридора. |

### Эффекты

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`glow_soft_white`](fx/glow_soft_white.png) | 32×32 | — | Мягкое белое свечение дизерингом. Подкладывается под объекты. |
| [`glow_soft_hazard`](fx/glow_soft_hazard.png) | 32×32 | — | Мягкое огненное свечение дизерингом. Подкладывается под объекты. |
| [`glow_soft_player`](fx/glow_soft_player.png) | 32×32 | — | Мягкое тёплое свечение дизерингом. Подкладывается под объекты. |
| [`glow_soft_lamp`](fx/glow_soft_lamp.png) | 32×32 | — | Мягкое фонарное свечение дизерингом. Подкладывается под объекты. |
| [`beam_flare`](fx/beam_flare.png) | 32×32 | — | Блик в начале или конце луча. |
| [`flash_burst`](fx/flash_burst.png) | 64×64 | — | Вспышка на сильную долю (экранный акцент). |
| [`beat_ring`](fx/beat_ring.png) | 64×64 | — | Тонкое кольцо, расходится на каждый удар музыки. |
| [`hit_spark`](fx/hit_spark.png) | 32×32 | — | Искры от попадания. |
| [`speed_lines`](fx/speed_lines.png) | 64×32 | — | Линии скорости для рывков. |
| [`hazard_stripes`](fx/hazard_stripes.png) | 32×32 | — | Бесшовная текстура полос для зон предупреждения. |
| [`telegraph_corners`](fx/telegraph_corners.png) | 32×32 | — | Уголки-рамка для выделения зоны атаки. |
| [`smoke_puff`](fx/smoke_puff.png) | 16×16 | — | Облачко дыма после взрыва. |
| [`fog_wisp_1`](fx/fog_wisp_1.png) | 64×16 | — | Клочок тумана: медленно плывёт поверх сцены. |
| [`fog_wisp_2`](fx/fog_wisp_2.png) | 64×16 | — | Клочок тумана: медленно плывёт поверх сцены. |
| [`fog_wisp_3`](fx/fog_wisp_3.png) | 64×16 | — | Клочок тумана: медленно плывёт поверх сцены. |
| [`raindrop`](fx/raindrop.png) | 2×8 | — | Капля дождя для ночной сцены. |
| [`dust_dot`](fx/dust_dot.png) | 3×3 | — | Пылинка в свете ламп. |
| [`ember`](fx/ember.png) | 3×3 | — | Тлеющая искра от огненных атак. |
| [`trail_dot`](fx/trail_dot.png) | 3×3 | — | Точка следа за огоньком. |

### Интерфейс

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`health_pip_full`](ui/health_pip_full.png) | 8×8 | — | Жизнь: полная (маленький огонёк). |
| [`health_pip_empty`](ui/health_pip_empty.png) | 8×8 | — | Жизнь: потеряна. |
| [`beat_marker`](ui/beat_marker.png) | 8×8 | — | Метка доли на шкале ритма. |
| [`beat_marker_strong`](ui/beat_marker_strong.png) | 8×8 | — | Метка сильной доли. |
| [`progress_bar_frame`](ui/progress_bar_frame.png) | 128×8 | — | Рамка полосы прогресса пути домой. |
| [`progress_bar_fill`](ui/progress_bar_fill.png) | 128×8 | — | Заливка полосы прогресса (обрезать по доле пути). |
| [`home_icon`](ui/home_icon.png) | 16×16 | — | Значок дома — цель уровня на карте. |
| [`key_icon`](ui/key_icon.png) | 12×8 | — | Ключ от дома (собирается на уровне). |
| [`map_pin`](ui/map_pin.png) | 12×16 | — | Метка «ты здесь» на карте пути. |
| [`checkpoint_marker`](ui/checkpoint_marker.png) | 16×16 | — | Флажок контрольной точки. |
| [`level_node`](ui/level_node.png) | 16×16 | — | Узел уровня на карте: открыт. |
| [`level_node_cleared`](ui/level_node_cleared.png) | 16×16 | — | Узел уровня: пройден. |
| [`level_node_locked`](ui/level_node_locked.png) | 16×16 | — | Узел уровня: закрыт. |
