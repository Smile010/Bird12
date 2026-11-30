# 2D-модели для ритм-игры с уворотами

Набор геометрических 2D-моделей, из которых можно собрать игру в жанре «ритм + bullet hell»:
игрок уворачивается от фигур, которые появляются и бьют в такт музыке.

![Превью всех моделей](preview.png)

Открой `index.html` в браузере: там галерея с анимацией и описанием каждой модели.

## Что внутри

| Папка | Что там |
|---|---|
| `celestial/` | Небесные тела: Луны во всех фазах, солнце, кометы, метеоры. Декор и крупные атаки. |
| `particles/` | Частицы — маленькие атаки: Пули, осколки, ноты и другие мелкие снаряды, которые летят пачками. |
| `attacks/` | Атаки: Лазеры, стены, шипы, пилы, волны, взрывы. У многих есть пара «предупреждение → удар». |
| `bosses/` | Боссы: Геометрические детали для сборки боссов: ядра, оболочки, руки, приспешники. |
| `player/` | Игрок: Фигуры игрока, цвета для кооператива и состояния: урон, щит, призрак, рывок. |
| `fx/` | Эффекты: Свечения, вспышки, искры, полосы. Урона не наносят. |
| `ui/` | Интерфейс: Здоровье, такт, прогресс уровня, контрольные точки, узлы карты уровней. |
| `png/` | PNG-версии всех моделей (копия структуры папок выше) |
| `manifest.json` | список моделей: файл, размер, точка привязки, хитбокс, теги, описание |
| `palette.json` | палитра |
| `index.html` | галерея для просмотра |
| `tools/` | скрипты, которые всё это генерируют |

Всего моделей: **142**.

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
sprites = {m["id"]: pygame.image.load("models/" + m["png"]).convert_alpha() for m in manifest["models"]}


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


### Небесные тела

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`moon_full`](celestial/moon_full.svg) | 256×256 | — | Полная луна с кратерами и мягким ореолом. Фон или основа для атак. |
| [`moon_gibbous`](celestial/moon_gibbous.svg) | 256×256 | — | Растущая луна (почти полная). |
| [`moon_half`](celestial/moon_half.svg) | 256×256 | — | Половина луны, неосвещённая часть едва видна. |
| [`moon_crescent`](celestial/moon_crescent.svg) | 256×256 | — | Лунный серп. |
| [`moon_thin_crescent`](celestial/moon_thin_crescent.svg) | 256×256 | — | Тонкий молодой месяц. |
| [`moon_hazard`](celestial/moon_hazard.svg) | 256×256 | да | Раскалённая луна с трещинами. Катится или падает на игрока как крупная атака. |
| [`moon_sickle`](celestial/moon_sickle.svg) | 256×256 | да | Опасный лунный серп: вращается и летит через арену. |
| [`moon_eclipse`](celestial/moon_eclipse.svg) | 256×256 | — | Затмение: тёмный диск с огненной короной. Фон для фазы босса. |
| [`moon_fragment_1`](celestial/moon_fragment_1.svg) | 96×96 | — | Обломок разбитой луны (декор после взрыва). |
| [`moon_fragment_2`](celestial/moon_fragment_2.svg) | 96×96 | — | Обломок разбитой луны (декор после взрыва). |
| [`moon_fragment_3`](celestial/moon_fragment_3.svg) | 96×96 | — | Обломок разбитой луны (декор после взрыва). |
| [`sun_flare`](celestial/sun_flare.svg) | 256×256 | да | Солнце с лучами. Пульсирует в такт и обжигает при касании. |
| [`planet_ringed`](celestial/planet_ringed.svg) | 256×256 | — | Планета с кольцом. Фоновый объект. |
| [`star_4point`](celestial/star_4point.svg) | 64×64 | — | Четырёхлучевая звезда-блик для фона. |
| [`star_5point`](celestial/star_5point.svg) | 64×64 | — | Пятиконечная звезда для фона. |
| [`comet`](celestial/comet.svg) | 256×96 | да | Комета с хвостом, летит вправо. Опасна только голова. |
| [`meteor_1`](celestial/meteor_1.svg) | 96×96 | да | Раскалённый метеор неправильной формы. Падает и вращается. |
| [`meteor_2`](celestial/meteor_2.svg) | 96×96 | да | Раскалённый метеор неправильной формы. Падает и вращается. |
| [`meteor_3`](celestial/meteor_3.svg) | 96×96 | да | Раскалённый метеор неправильной формы. Падает и вращается. |
| [`black_hole`](celestial/black_hole.svg) | 256×256 | — | Чёрная дыра с аккреционным диском. Фон или центр притяжения. |

### Частицы — маленькие атаки

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`orb_small`](particles/orb_small.svg) | 32×32 | да | Маленькая светящаяся пуля — основной снаряд. |
| [`orb_medium`](particles/orb_medium.svg) | 64×64 | да | Средняя пуля. |
| [`orb_large`](particles/orb_large.svg) | 128×128 | да | Крупный шар; при ударе распадается на мелкие пули. |
| [`pellet_round`](particles/pellet_round.svg) | 32×32 | да | Круглая «твёрдая» пуля с ободком. |
| [`pellet_square`](particles/pellet_square.svg) | 32×32 | да | Квадратная пуля. |
| [`pellet_diamond`](particles/pellet_diamond.svg) | 32×32 | да | Ромбовидная пуля. |
| [`pellet_triangle`](particles/pellet_triangle.svg) | 32×32 | да | Треугольная пуля, остриё смотрит по направлению полёта. |
| [`pellet_hex`](particles/pellet_hex.svg) | 32×32 | да | Шестиугольная пуля. |
| [`spark`](particles/spark.svg) | 32×32 | да | Искра: крошечный быстрый снаряд. |
| [`shard_1`](particles/shard_1.svg) | 48×48 | да | Острый осколок, летит остриём вперёд. |
| [`shard_2`](particles/shard_2.svg) | 48×48 | да | Острый осколок, летит остриём вперёд. |
| [`shard_3`](particles/shard_3.svg) | 48×48 | да | Острый осколок, летит остриём вперёд. |
| [`needle`](particles/needle.svg) | 64×16 | да | Игла: длинный тонкий снаряд для быстрых очередей. |
| [`ring_bullet`](particles/ring_bullet.svg) | 48×48 | да | Пуля-кольцо. |
| [`star_bullet`](particles/star_bullet.svg) | 48×48 | да | Звезда-пуля, вращается в полёте. |
| [`arrow_bullet`](particles/arrow_bullet.svg) | 48×48 | да | Стрела-пуля. |
| [`plus_bullet`](particles/plus_bullet.svg) | 40×40 | да | Пуля-крестик. |
| [`note_bullet`](particles/note_bullet.svg) | 48×48 | да | Пуля-нота: летит в ритм музыки. |
| [`double_note_bullet`](particles/double_note_bullet.svg) | 64×64 | да | Двойная нота (две восьмые). |
| [`crescent_bullet`](particles/crescent_bullet.svg) | 48×48 | да | Пуля-полумесяц, выпуклой стороной вперёд. |
| [`streak`](particles/streak.svg) | 64×16 | да | Светящийся росчерк — быстрая пуля с шлейфом. |
| [`bubble`](particles/bubble.svg) | 48×48 | да | Полупрозрачный пузырь-пуля. |
| [`debris_1`](particles/debris_1.svg) | 24×24 | — | Мелкий обломок после взрыва (без урона). |
| [`debris_2`](particles/debris_2.svg) | 24×24 | — | Мелкий обломок после взрыва (без урона). |
| [`debris_3`](particles/debris_3.svg) | 24×24 | — | Мелкий обломок после взрыва (без урона). |
| [`debris_4`](particles/debris_4.svg) | 24×24 | — | Мелкий обломок после взрыва (без урона). |

### Атаки

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`laser_telegraph`](attacks/laser_telegraph.svg) | 512×64 | — | Предупреждение о лазере: пунктирная полоса там, где через такт ударит луч. Тянется по ширине. |
| [`laser_active`](attacks/laser_active.svg) | 512×64 | да | Лазерный луч: белое ядро, огненные края, свечение. Тянется по ширине. |
| [`laser_thick_telegraph`](attacks/laser_thick_telegraph.svg) | 512×192 | — | Предупреждение о толстом лазере. |
| [`laser_thick_active`](attacks/laser_thick_active.svg) | 512×192 | да | Толстый лазер на полэкрана. |
| [`laser_emitter`](attacks/laser_emitter.svg) | 96×96 | да | Излучатель лазера: ставится в начало луча, крутится перед выстрелом. |
| [`cross_laser_telegraph`](attacks/cross_laser_telegraph.svg) | 512×512 | — | Предупреждение о лазерном кресте. |
| [`cross_laser_active`](attacks/cross_laser_active.svg) | 512×512 | да | Лазерный крест со вспышкой в центре. Часто вращается. |
| [`pillar_telegraph`](attacks/pillar_telegraph.svg) | 128×512 | — | Предупреждение о падающей колонне. |
| [`pillar_active`](attacks/pillar_active.svg) | 128×512 | да | Сплошная колонна-стена. Тянется по высоте. |
| [`wall_block`](attacks/wall_block.svg) | 128×128 | да | Блок-стена: из таких собирают коридоры и лабиринты. |
| [`falling_block_telegraph`](attacks/falling_block_telegraph.svg) | 128×128 | — | Предупреждение: сюда упадёт блок. |
| [`falling_block`](attacks/falling_block.svg) | 128×128 | да | Падающий ящик с крестовиной. |
| [`spike_single`](attacks/spike_single.svg) | 64×64 | да | Одиночный шип остриём вверх. |
| [`spike_row`](attacks/spike_row.svg) | 512×64 | да | Ряд шипов на основании: пол или потолок арены. |
| [`spike_ball`](attacks/spike_ball.svg) | 128×128 | да | Шипастый шар. |
| [`saw_blade`](attacks/saw_blade.svg) | 128×128 | да | Циркулярная пила. Быстро вращается. |
| [`shockwave_ring`](attacks/shockwave_ring.svg) | 256×256 | да | Ударная волна: кольцо расширяется от центра. |
| [`shockwave_thin`](attacks/shockwave_thin.svg) | 256×256 | да | Тонкая ударная волна. |
| [`ring_gap`](attacks/ring_gap.svg) | 256×256 | да | Кольцо с проходом: игрок должен проскочить в щель. Вращается. |
| [`pulse_telegraph`](attacks/pulse_telegraph.svg) | 256×256 | — | Предупреждение о круговом взрыве. |
| [`pulse_active`](attacks/pulse_active.svg) | 256×256 | да | Круговой взрыв: заливка на месте предупреждения. |
| [`bomb_core`](attacks/bomb_core.svg) | 96×96 | да | Бомба: пульсирует несколько тактов и взрывается пулями. |
| [`bomb_armed`](attacks/bomb_armed.svg) | 128×128 | да | Взведённая бомба с пунктирным радиусом взрыва. |
| [`explosion_burst`](attacks/explosion_burst.svg) | 256×256 | да | Вспышка взрыва (1–2 кадра после бомбы). |
| [`shrapnel_ring`](attacks/shrapnel_ring.svg) | 256×256 | да | Кольцо осколков, разлетающихся от центра. |
| [`rotating_bar`](attacks/rotating_bar.svg) | 512×64 | да | Вращающаяся балка с осью в центре. |
| [`spinner_cross`](attacks/spinner_cross.svg) | 256×256 | да | Крестовина из двух балок: вращается в центре арены. |
| [`spinner_tri`](attacks/spinner_tri.svg) | 256×256 | да | Трёхлопастная вертушка. |
| [`homing_missile`](attacks/homing_missile.svg) | 96×48 | да | Самонаводящаяся ракета с огненным хвостом. |
| [`wave_band`](attacks/wave_band.svg) | 512×128 | да | Синусоидальная волна-лента. Ползёт по экрану. |
| [`zigzag_beam`](attacks/zigzag_beam.svg) | 512×96 | да | Зигзагообразный разряд-молния. |
| [`spiral_arms`](attacks/spiral_arms.svg) | 256×256 | да | Трёхрукавная спираль из пуль (вращающийся узор). |
| [`bullet_ring`](attacks/bullet_ring.svg) | 256×256 | да | Кольцо из 16 пуль — классический залп во все стороны. |
| [`bullet_fan`](attacks/bullet_fan.svg) | 256×256 | да | Веер пуль из точки слева (точка привязки — источник залпа). |
| [`cone_telegraph`](attacks/cone_telegraph.svg) | 512×512 | — | Предупреждение о конусном ударе 60°. Привязка — вершина слева. |
| [`cone_active`](attacks/cone_active.svg) | 512×512 | да | Конусный удар-выдох на 60°. Привязка — вершина слева. |
| [`grid_cell_telegraph`](attacks/grid_cell_telegraph.svg) | 64×64 | — | Клетка пола перед ударом (атаки по сетке). |
| [`grid_cell_active`](attacks/grid_cell_active.svg) | 64×64 | да | Клетка пола, которая бьёт. |
| [`beat_square`](attacks/beat_square.svg) | 128×128 | да | Квадрат, который пульсирует строго в такт. |
| [`crusher`](attacks/crusher.svg) | 256×128 | да | Пресс с зубьями: опускается сверху и давит. |
| [`shuriken`](attacks/shuriken.svg) | 96×96 | да | Сюрикен-вертушка. |
| [`orbit_shards`](attacks/orbit_shards.svg) | 256×256 | да | Восемь осколков по орбите: вращаются вокруг босса или игрока. |
| [`warning_sign`](attacks/warning_sign.svg) | 128×128 | — | Знак «!» перед опасной атакой. |
| [`warning_arrow`](attacks/warning_arrow.svg) | 128×128 | — | Стрелка с краю экрана: оттуда прилетит атака. |
| [`snake_head`](attacks/snake_head.svg) | 64×64 | да | Голова змейки: за ней тянется цепочка сегментов. |
| [`snake_segment`](attacks/snake_segment.svg) | 48×48 | да | Сегмент тела змейки. |
| [`snake_tail`](attacks/snake_tail.svg) | 48×48 | да | Хвост змейки (смотрит назад, влево). |

### Боссы

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`boss_core_hex`](bosses/boss_core_hex.svg) | 256×256 | да | Ядро босса из вложенных шестиугольников. |
| [`boss_core_rings`](bosses/boss_core_rings.svg) | 256×256 | да | Ядро в кольцах с разрывами. Кольца можно вращать в разные стороны. |
| [`boss_shell_arc`](bosses/boss_shell_arc.svg) | 256×256 | да | Сегмент брони (90°). Четыре копии с поворотом образуют оболочку вокруг ядра. |
| [`boss_crown`](bosses/boss_crown.svg) | 256×128 | да | Корона из шипов — сверху на ядре босса. |
| [`boss_arm`](bosses/boss_arm.svg) | 384×64 | да | Рука-клинок босса. Точка привязки — сустав слева, вокруг него махать. |
| [`boss_lunar`](bosses/boss_lunar.svg) | 256×256 | да | Лунный босс: огромный огненный серп со свитой из пуль. |
| [`boss_minion_diamond`](bosses/boss_minion_diamond.svg) | 64×64 | да | Приспешник-ромб. |
| [`boss_minion_tri`](bosses/boss_minion_tri.svg) | 64×64 | да | Приспешник-треугольник, летит остриём вперёд. |
| [`boss_minion_square`](bosses/boss_minion_square.svg) | 64×64 | да | Приспешник-квадрат с крестом. |

### Игрок

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`player_square`](player/player_square.svg) | 48×48 | — | Игрок-квадрат. |
| [`player_circle`](player/player_circle.svg) | 48×48 | — | Игрок-круг. |
| [`player_triangle`](player/player_triangle.svg) | 48×48 | — | Игрок-треугольник. |
| [`player_diamond`](player/player_diamond.svg) | 48×48 | — | Игрок-ромб. |
| [`player_hex`](player/player_hex.svg) | 48×48 | — | Игрок-шестиугольник. |
| [`player_diamond_violet`](player/player_diamond_violet.svg) | 48×48 | — | Игрок-ромб, фиолетовый — для кооператива. |
| [`player_diamond_yellow`](player/player_diamond_yellow.svg) | 48×48 | — | Игрок-ромб, жёлтый — для кооператива. |
| [`player_diamond_blue`](player/player_diamond_blue.svg) | 48×48 | — | Игрок-ромб, синий — для кооператива. |
| [`player_hurt`](player/player_hurt.svg) | 48×48 | — | Кадр получения урона: белая вспышка. |
| [`player_shield`](player/player_shield.svg) | 64×64 | — | Игрок под щитом. |
| [`player_ghost`](player/player_ghost.svg) | 48×48 | — | Призрак: неуязвимость после урона или возрождение. |
| [`player_dash_trail`](player/player_dash_trail.svg) | 128×48 | — | След рывка. Привязка — правый край, ставится позади игрока. |
| [`player_fragment_1`](player/player_fragment_1.svg) | 16×16 | — | Осколок игрока при «смерти» (разлетаются в стороны). |
| [`player_fragment_2`](player/player_fragment_2.svg) | 16×16 | — | Осколок игрока при «смерти» (разлетаются в стороны). |
| [`player_fragment_3`](player/player_fragment_3.svg) | 16×16 | — | Осколок игрока при «смерти» (разлетаются в стороны). |
| [`player_fragment_4`](player/player_fragment_4.svg) | 16×16 | — | Осколок игрока при «смерти» (разлетаются в стороны). |

### Эффекты

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`glow_soft_white`](fx/glow_soft_white.svg) | 128×128 | — | Мягкое белое свечение. Подкладывается под объекты. |
| [`glow_soft_hazard`](fx/glow_soft_hazard.svg) | 128×128 | — | Мягкое огненное свечение. Подкладывается под объекты. |
| [`glow_soft_player`](fx/glow_soft_player.svg) | 128×128 | — | Мягкое мятное свечение. Подкладывается под объекты. |
| [`beam_flare`](fx/beam_flare.svg) | 128×128 | — | Блик в начале или конце луча. |
| [`flash_burst`](fx/flash_burst.svg) | 256×256 | — | Белая вспышка на сильную долю (экранный акцент). |
| [`beat_ring`](fx/beat_ring.svg) | 256×256 | — | Тонкое кольцо, расходится на каждый удар музыки. |
| [`hit_spark`](fx/hit_spark.svg) | 128×128 | — | Искры от попадания или столкновения. |
| [`speed_lines`](fx/speed_lines.svg) | 256×128 | — | Линии скорости для рывков и быстрых участков. |
| [`hazard_stripes`](fx/hazard_stripes.svg) | 128×128 | — | Бесшовная текстура полос для зон предупреждения. |
| [`telegraph_corners`](fx/telegraph_corners.svg) | 128×128 | — | Уголки-рамка для выделения зоны атаки. Растягиваются. |
| [`smoke_puff`](fx/smoke_puff.svg) | 64×64 | — | Облачко дыма после взрыва или приземления. |
| [`dust_dot`](fx/dust_dot.svg) | 16×16 | — | Пылинка для фона. |
| [`ember`](fx/ember.svg) | 16×16 | — | Тлеющая искра (летит от огненных атак). |
| [`trail_dot`](fx/trail_dot.svg) | 16×16 | — | Точка следа за игроком. |

### Интерфейс

| Модель | Размер | Урон | Описание |
|---|---|---|---|
| [`health_pip_full`](ui/health_pip_full.svg) | 32×32 | — | Ячейка здоровья: полная. |
| [`health_pip_empty`](ui/health_pip_empty.svg) | 32×32 | — | Ячейка здоровья: пустая. |
| [`beat_marker`](ui/beat_marker.svg) | 32×32 | — | Метка доли на шкале ритма. |
| [`beat_marker_strong`](ui/beat_marker_strong.svg) | 32×32 | — | Метка сильной доли. |
| [`progress_bar_frame`](ui/progress_bar_frame.svg) | 512×32 | — | Рамка полосы прогресса уровня. |
| [`progress_bar_fill`](ui/progress_bar_fill.svg) | 512×32 | — | Заливка полосы прогресса (обрезать по доле пройденного). |
| [`checkpoint_marker`](ui/checkpoint_marker.svg) | 64×64 | — | Флажок контрольной точки. |
| [`level_node`](ui/level_node.svg) | 64×64 | — | Узел уровня на карте: открыт. |
| [`level_node_cleared`](ui/level_node_cleared.svg) | 64×64 | — | Узел уровня: пройден. |
| [`level_node_locked`](ui/level_node_locked.svg) | 64×64 | — | Узел уровня: закрыт. |
