# ДЗ 2 — серия «Хранилище»

**Тема:** Архив
**Контраст по Иттену:** контраст дополнительных цветов (хроматический)
- 01 — синий / оранжевый
- 02 — фиолетовый / жёлтый
- 03 — зелёный / красный

**Композиция:** геометрическая
- 01 — круг
- 02 — треугольник
- 03 — квадрат (рамка в рамке)

**Что объединяет серию:** фотореализм, формат 16:9, строго фронтальная или верхняя камера с симметрией, один жёсткий источник света сверху, тёмный фон и минимализм. В каждом кадре есть белые хлопковые перчатки архивариуса.

---

## Настройки (Ideogram)
- Model: последняя (3.0), Style: **Realistic**
- Aspect ratio: **16:9**
- **Magic Prompt: OFF** (иначе нейросеть перепишет сюжет)
- Negative prompt (во всех трёх):
  `text, letters, watermark, logo, people, faces, hands, blurry, deformed, clutter, cartoon, low quality`

В Leonardo: модель Phoenix или Lucid, 16:9, тот же negative prompt, Style: Cinematic / Photography.

---

## 01 — Круг · синий / оранжевый
```
Top-down view of vintage microfilm reels arranged in a perfect circle on a deep blue linoleum floor of an archive vault, a pair of white cotton archivist gloves lying in the exact center, bright orange light pool filling the inside of the circle, deep blue shadows outside the circle, strict two-color palette of blue and orange, perfectly centered, minimalist composition, cinematic photography, 35mm film grain, high detail
```

## 02 — Треугольник · фиолетовый / жёлтый
```
Frontal symmetrical view of yellow cardboard archive boxes stacked into a stepped pyramid in a narrow corridor between tall compact rolling shelves, a pair of white cotton archivist gloves resting on the top box, bright yellow spotlight on the pyramid, deep violet shadows and violet-lit metal shelving, strict two-color palette of violet and yellow, perfectly centered, minimalist composition, cinematic photography, 35mm film grain, high detail
```

## 03 — Квадрат · зелёный / красный
```
Frontal symmetrical view of a wall of dark green wooden card catalog drawers forming a square grid, one single red drawer pulled out in the exact center, a pair of white cotton archivist gloves folded on the open red drawer, single hard overhead light, deep green shadows, strict two-color palette of green and red, perfectly centered, minimalist composition, cinematic photography, 35mm film grain, high detail
```

---

## Советы
- Для каждой картинки делай **отдельный промт** (так и задумано), бери лучший вариант.
- Если цвета «плывут», добавь в конец: `strict two-color palette of blue and orange` (или подставь свою пару цветов).
- Если нарушена симметрия, добавь `perfectly centered`.
- Готовые файлы сохрани в `hw2/series/` как `01.png`, `02.png`, `03.png` (можно .jpg), а затем запусти `python3 make_presentation.py`.
