from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

AUTHOR = "Егор Кармишен"

BG = RGBColor(0x0B, 0x0B, 0x0B)
WHITE = RGBColor(0xEE, 0xEE, 0xEE)
GREY = RGBColor(0x8A, 0x8A, 0x8A)
GREEN = RGBColor(0x5C, 0xF2, 0xA0)
RED = RGBColor(0xFF, 0x46, 0x46)
MONO = "Menlo"
SANS = "Helvetica Neue"

W, H = Inches(13.333), Inches(7.5)
IMG_RATIO = 733 / 1024

PART1_TEXT = (
    "В 1883 году «Неизвестная» Крамского шокировала публику анонимностью: кто она — "
    "аристократка или содержанка — так и не узнали. Сегодня такая загадка невозможна. "
    "Я сохранил жанр портрета, зимний Невский и отстранённый взгляд героини, но пересадил её "
    "из коляски в такси, а на лицо наложил рамку системы распознавания лиц. Камеры на фасадах "
    "узнают её за секунду: «совпадение 94,8%». Название становится иронией — в городе тотальной "
    "слежки неизвестных больше нет, а приватность стала роскошью."
)

SERIES_IDEA = (
    "«Отчаянного человека» Курбе сейчас чаще видят не в музее, а в чатах — как мем, который кидают, "
    "когда всё горит. Мне стало интересно, что остаётся от картины, если её бесконечно пересылать. "
    "Каждый репост немного портит изображение: мессенджер его сжимает, кто-то делает скриншот, кто-то "
    "обрезает. По отдельности это незаметно, но после тысячи пересылок от лица почти ничего не остаётся, "
    "только поза с руками на голове. По-моему, примерно так же стирается и сама эмоция, когда настоящее "
    "отчаяние превращают в шутку про дедлайн."
)

SERIES_TECH = (
    "Делал на Python. Написал скрипт, который повторяет то, что происходит с картинкой при пересылке: "
    "сохраняет её в JPEG в плохом качестве, чуть уменьшает и растягивает обратно, сдвигает на пиксель, "
    "добавляет резкость. Иногда он «делает скриншот»: вставляет картинку в окно мессенджера и криво "
    "обрезает. После 300-го круга цвета начинают пересвечиваться, как у пережаренных мемов. Сам я ничего "
    "не дорисовывал — всё, что видно, накопилось само за 1000 повторов. В серию взял 1, 50, 200, 500 "
    "и 1000-й репосты."
)

WORKS = [
    ("repost/01_repost_0001.png", "01 / 05", "Репост №1. Свежий мем", GREEN),
    ("repost/02_repost_0050.png", "02 / 05", "Репост №50. Поплыли цвета", GREEN),
    ("repost/03_repost_0200.png", "03 / 05", "Репост №200. Скриншот скриншота", GREEN),
    ("repost/04_repost_0500.png", "04 / 05", "Репост №500. Пережарен", RED),
    ("repost/05_repost_1000.png", "05 / 05", "Репост №1000. Остались только руки на голове", RED),
]

WORK_RATIO = 820 / 962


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


def main():
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    m = Inches(0.6)

    s = new_slide(prs)
    text(s, m, Inches(2.6), W - 2 * m, Inches(1.2), AUTHOR, 54, WHITE, bold=True)
    text(s, m, Inches(3.8), W - 2 * m, Inches(0.6), "Домашнее задание 1 · Современное искусство", 20, GREY)
    s = new_slide(prs)
    text(s, m, Inches(0.35), W - 2 * m, Inches(0.6), "Часть I. «Неизвестная», 2026", 26, WHITE, bold=True)
    ih = Inches(4.0)
    lw, rw = int(ih * 842 / 631), int(ih / IMG_RATIO)
    gap = Inches(0.4)
    lx = int((W - lw - rw - gap) / 2)
    rx = lx + lw + gap
    top = Inches(1.15)
    s.shapes.add_picture("image.png", lx, top, lw, ih)
    s.shapes.add_picture("part1_modern.jpg", rx, top, rw, ih)
    cap_y = top + ih + Inches(0.08)
    text(s, lx, cap_y, lw, Inches(0.3), "И. Крамской. Неизвестная, 1883", 11, GREY)
    text(s, rx, cap_y, rw, Inches(0.3), "Переосмысление, 2026 (нейросеть)", 11, GREY)
    text(s, lx, cap_y + Inches(0.45), lw + gap + rw, Inches(1.6), PART1_TEXT, 13, WHITE)

    s = new_slide(prs)
    text(s, m, Inches(0.5), Inches(7.6), Inches(0.8), "Часть II. «Отчаяние ×1000»", 32, WHITE, bold=True)
    text(s, m, Inches(1.25), Inches(7.6), Inches(0.4), "серия из пяти работ · глитч-арт", 14, GREEN, MONO)
    text(s, m, Inches(1.9), Inches(7.4), Inches(2.6), SERIES_IDEA, 13.5, WHITE)
    text(s, m, Inches(4.55), Inches(7.4), Inches(0.4), "Как сделано", 15, GREY, bold=True)
    text(s, m, Inches(4.95), Inches(7.4), Inches(2.2), SERIES_TECH, 13.5, WHITE)
    tw = Inches(3.7)
    tx = W - m - tw
    for i, (path, *_rest) in enumerate([WORKS[0], WORKS[4]]):
        s.shapes.add_picture(path, tx, Inches(0.5) + i * Inches(3.4), tw, int(tw * WORK_RATIO))

    s = new_slide(prs)
    text(s, m, Inches(0.35), W - 2 * m, Inches(0.6), "«Отчаяние ×1000» — серия целиком", 24, WHITE, bold=True)
    sh = Inches(5.9)
    sw2 = int(sh * 1539 / 892)
    s.shapes.add_picture("repost/all_in_one.png", int((W - sw2) / 2), Inches(1.1), sw2, sh)

    for path, num, status, color in WORKS:
        s = new_slide(prs)
        ih = Inches(6.5)
        iw = int(ih / WORK_RATIO)
        s.shapes.add_picture(path, int((W - iw) / 2), Inches(0.25), iw, ih)
        text(s, int((W - iw) / 2), Inches(6.85), Inches(3), Inches(0.4), num, 13, GREY, MONO)
        text(s, int((W + iw) / 2) - Inches(6), Inches(6.85), Inches(6), Inches(0.4), status, 13, color, MONO, align=PP_ALIGN.RIGHT)

    prs.save("presentation.pptx")
    print("presentation.pptx")


if __name__ == "__main__":
    main()
