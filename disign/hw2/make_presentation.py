import subprocess
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

AUTHOR = "Егор Кармишен"
GROUP = "Группа М8О-415Б-23"

BG = RGBColor(0x0B, 0x0B, 0x0B)
WHITE = RGBColor(0xEE, 0xEE, 0xEE)
GREY = RGBColor(0x8A, 0x8A, 0x8A)
DIM = RGBColor(0x2A, 0x2A, 0x2A)
MONO = "Menlo"
SANS = "Helvetica Neue"

W, H = Inches(13.333), Inches(7.5)
M = Inches(0.6)

CONTRAST = (
    "Контраст дополнительных цветов (хроматический). В каждой работе — одна пара "
    "противоположных цветов круга Иттена: холодный фон и тёплый смысловой центр."
)
COMPOSITION = (
    "Геометрическая композиция. Объекты выстроены в простую фигуру — круг, "
    "треугольник, квадрат — и вписаны в строго симметричный кадр."
)
UNITY = (
    "Фотореализм, формат 16:9, фронтальная или верхняя камера, один жёсткий источник света, "
    "тёмное пространство архива. В каждом кадре — белые перчатки архивариуса: "
    "след человека, который хранит память, но сам остаётся за кадром."
)
NEGATIVE = "text, letters, watermark, logo, people, faces, hands, blurry, deformed, clutter, cartoon, low quality"

WORKS = [
    dict(
        num="01", shape="КРУГ", title="Плёнка",
        pair=("синий", "оранжевый"), colors=(RGBColor(0x1F, 0x6F, 0xA8), RGBColor(0xE8, 0x8A, 0x2B)),
        prompt="Top-down view of vintage microfilm reels arranged in a perfect circle on a deep blue linoleum floor of an archive vault, a pair of white cotton archivist gloves lying in the exact center, bright orange light pool filling the inside of the circle, deep blue shadows outside the circle, strict two-color palette of blue and orange, perfectly centered, minimalist composition, cinematic photography, 35mm film grain, high detail",
    ),
    dict(
        num="02", shape="ТРЕУГОЛЬНИК", title="Фонд",
        pair=("фиолетовый", "жёлтый"), colors=(RGBColor(0x6A, 0x5A, 0xB0), RGBColor(0xF0, 0xC0, 0x30)),
        prompt="Frontal symmetrical view of yellow cardboard archive boxes stacked into a stepped pyramid in a narrow corridor between tall compact rolling shelves, a pair of white cotton archivist gloves resting on the top box, bright yellow spotlight on the pyramid, deep violet shadows and violet-lit metal shelving, strict two-color palette of violet and yellow, perfectly centered, minimalist composition, cinematic photography, 35mm film grain, high detail",
    ),
    dict(
        num="03", shape="КВАДРАТ", title="Картотека",
        pair=("зелёный", "красный"), colors=(RGBColor(0x1E, 0x6B, 0x4F), RGBColor(0xC8, 0x3A, 0x2E)),
        prompt="Frontal symmetrical view of a wall of dark green wooden card catalog drawers forming a square grid, one single red drawer pulled out in the exact center, a pair of white cotton archivist gloves folded on the open red drawer, single hard overhead light, deep green shadows, strict two-color palette of green and red, perfectly centered, minimalist composition, cinematic photography, 35mm film grain, high detail",
    ),
]


NEGATIVE_RU = "текст, буквы, водяной знак, логотип, люди, лица, руки, размытость, искажения, визуальный мусор, мультяшность, низкое качество"

PROMPTS_RU = {
    "01": "Вид сверху: старые катушки микрофильма выложены идеальным кругом на тёмно-синем линолеуме архивного хранилища, в самом центре — пара белых хлопковых перчаток архивариуса, яркое оранжевое пятно света заполняет круг изнутри, глубокие синие тени снаружи круга, строгая палитра из двух цветов — синего и оранжевого, идеальная центровка, минималистичная композиция, кинематографичная фотография, зерно 35-мм плёнки, высокая детализация",
    "02": "Фронтальный симметричный вид: жёлтые картонные архивные коробки сложены ступенчатой пирамидой в узком проходе между высокими передвижными стеллажами, на верхней коробке — пара белых хлопковых перчаток архивариуса, яркий жёлтый прожектор направлен на пирамиду, глубокие фиолетовые тени и металлические стеллажи в фиолетовом свете, строгая палитра из двух цветов — фиолетового и жёлтого, идеальная центровка, минималистичная композиция, кинематографичная фотография, зерно 35-мм плёнки, высокая детализация",
    "03": "Фронтальный симметричный вид: стена из тёмно-зелёных деревянных ящиков картотеки образует квадратную сетку, ровно в центре выдвинут единственный красный ящик, на нём сложена пара белых хлопковых перчаток архивариуса, один жёсткий верхний свет, глубокие зелёные тени, строгая палитра из двух цветов — зелёного и красного, идеальная центровка, минималистичная композиция, кинематографичная фотография, зерно 35-мм плёнки, высокая детализация",
}


def find_image(num):
    for ext in ("png", "jpg", "jpeg", "webp"):
        p = Path("series") / f"{num}.{ext}"
        if p.exists():
            return p
    raise FileNotFoundError(f"series/{num}.png не найден")


def new_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    return s


def text(slide, x, y, w, h, value, size=14, color=WHITE, font=SANS, bold=False, align=PP_ALIGN.LEFT, spacing=1.15):
    tf = slide.shapes.add_textbox(x, y, w, h).text_frame
    tf.word_wrap = True
    for i, line in enumerate(value.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.font.name = font
        r.font.bold = bold
    return tf


def rect(slide, x, y, w, h, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def picture(slide, path, x, y, w):
    iw, ih = Image.open(path).size
    h = int(w * ih / iw)
    slide.shapes.add_picture(str(path), x, y, w, h)
    return h


def swatches(slide, x, y, colors, size=Inches(0.28)):
    for i, c in enumerate(colors):
        rect(slide, x + i * size, y, size, size, c)


def main():
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    images = [find_image(w["num"]) for w in WORKS]

    s = new_slide(prs)
    text(s, M, Inches(2.6), W - 2 * M, Inches(1.2), AUTHOR, 54, bold=True)
    text(s, M, Inches(3.8), W - 2 * M, Inches(0.6), GROUP, 22, GREY)
    text(s, M, Inches(4.4), W - 2 * M, Inches(0.6), "Домашнее задание 2 · Серия «Хранилище»", 20, GREY)
    for i, w in enumerate(WORKS):
        swatches(s, M + i * Inches(0.75), Inches(6.55), w["colors"])
    text(s, M + Inches(2.4), Inches(6.5), Inches(6), Inches(0.4), "ARCHIVE / 3 WORKS / IDEOGRAM 3.0", 12, GREY, MONO)

    s = new_slide(prs)
    text(s, M, Inches(0.5), Inches(7.4), Inches(0.8), "Тема: Архив", 32, bold=True)
    text(s, M, Inches(1.25), Inches(7.4), Inches(0.4), "серия «Хранилище» · три работы", 14, GREY, MONO)
    y = Inches(2.0)
    for label, body in (("Контраст по Иттену", CONTRAST), ("Тип композиции", COMPOSITION), ("Что объединяет серию", UNITY)):
        text(s, M, y, Inches(7.4), Inches(0.4), label, 15, GREY, bold=True)
        text(s, M, y + Inches(0.38), Inches(7.4), Inches(1.4), body, 13.5)
        y += Inches(1.7)
    cx = Inches(8.9)
    text(s, cx, Inches(0.6), Inches(3.8), Inches(0.4), "КОНТРАСТ / ФИГУРА", 12, GREY, MONO)
    for i, w in enumerate(WORKS):
        ry = Inches(1.3) + i * Inches(1.9)
        rect(s, cx, ry, Inches(0.9), Inches(1.4), w["colors"][0])
        rect(s, cx + Inches(0.9), ry, Inches(0.9), Inches(1.4), w["colors"][1])
        text(s, cx + Inches(2.0), ry + Inches(0.15), Inches(2.4), Inches(0.4), f"{w['num']} / {w['shape']}", 13, WHITE, MONO)
        text(s, cx + Inches(2.0), ry + Inches(0.6), Inches(2.4), Inches(0.7), f"{w['pair'][0]}\n{w['pair'][1]}", 12, GREY)

    s = new_slide(prs)
    text(s, M, Inches(0.35), W - 2 * M, Inches(0.6), "«Хранилище» — серия целиком", 24, bold=True)
    gap = Inches(0.2)
    cw = int((W - 2 * M - 2 * gap) / 3)
    for i, (path, w) in enumerate(zip(images, WORKS)):
        x = M + i * (cw + gap)
        h = picture(s, path, x, Inches(2.3), cw)
        swatches(s, x, Inches(2.3) + h + Inches(0.15), w["colors"], Inches(0.2))
        text(s, x + Inches(0.5), Inches(2.3) + h + Inches(0.08), cw, Inches(0.4), f"{w['num']} / {w['shape']}", 12, GREY, MONO)
        text(s, x, Inches(2.3) + h + Inches(0.5), cw, Inches(0.4), f"«{w['title']}»", 14)

    for path, w in zip(images, WORKS):
        s = new_slide(prs)
        px = Inches(0.4)
        iw = Inches(9.0)
        iw_px, ih_px = Image.open(path).size
        ih = int(iw * ih_px / iw_px)
        top = int((H - ih) / 2)
        picture(s, path, px, top, iw)
        cx = px + iw + Inches(0.35)
        cw = W - cx - Inches(0.4)
        text(s, cx, top - Inches(0.05), cw, Inches(0.4), f"{w['num']} / 03", 12, GREY, MONO)
        text(s, cx, top + Inches(0.3), cw, Inches(0.6), f"«{w['title']}»", 26, bold=True)
        swatches(s, cx, top + Inches(1.0), w["colors"], Inches(0.22))
        text(s, cx + Inches(0.55), top + Inches(0.95), cw - Inches(0.55), Inches(0.5),
             f"{w['shape'].lower()}\n{w['pair'][0]} / {w['pair'][1]}", 10, GREY, MONO, spacing=1.0)
        text(s, cx, top + Inches(1.5), cw, Inches(0.3), "ПРОМТ", 10, GREY, MONO)
        text(s, cx, top + Inches(1.75), cw, Inches(2.3), PROMPTS_RU[w["num"]], 9, WHITE, spacing=1.1)
        text(s, cx, top + ih - Inches(0.82), cw, Inches(0.3), "НЕГАТИВНЫЙ ПРОМТ", 10, GREY, MONO)
        text(s, cx, top + ih - Inches(0.58), cw, Inches(0.6), NEGATIVE_RU, 9, GREY, spacing=1.1)

    prs.save("presentation.pptx")
    print("presentation.pptx")
    export_pdf()


def export_pdf():
    pptx = Path("presentation.pptx").resolve()
    pdf = pptx.with_suffix(".pdf")
    script = f'''
    tell application "Keynote"
        set d to open POSIX file "{pptx}"
        delay 2
        export d to POSIX file "{pdf}" as PDF
        close d saving no
    end tell
    '''
    subprocess.run(["osascript", "-e", script], check=True)
    print(pdf.name)


if __name__ == "__main__":
    main()
