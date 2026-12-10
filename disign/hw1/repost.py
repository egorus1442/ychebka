"""Серия «Отчаяние ×1000»: 1000 циклов репоста «Отчаянного человека» Курбе.

Каждый цикл — то, что делает с картинкой мессенджер или соцсеть:
пережатие JPEG, ресайз, сдвиг, иногда скриншот с кадрированием и «прожарка».
Запуск: .venv/bin/python repost.py  ->  результат в папке repost/
"""
import io
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SRC = Path("courbet.jpg")
OUT = Path("repost")
IMPACT = "/System/Library/Fonts/Supplemental/Impact.ttf"
SANS = "/System/Library/Fonts/Supplemental/Arial.ttf"

SNAPSHOTS = [1, 50, 200, 500, 1000]
SCREENSHOTS = {60, 140, 260, 400, 560, 720, 880}
CAPTION = "КОГДА ДЕДЛАЙН БЫЛ ВЧЕРА"


def meme_caption(img):
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(IMPACT, 58)
    w = d.textlength(CAPTION, font=font)
    d.text(((img.width - w) / 2, 14), CAPTION, font=font, fill="white", stroke_width=4, stroke_fill="black")
    return img


def jpeg(img, q):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=q, subsampling=2)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def resize_roundtrip(img, rnd):
    w, h = img.size
    k = rnd.uniform(0.9, 0.98)
    small = img.resize((int(w * k), int(h * k)), Image.BILINEAR)
    return small.resize((w, h), Image.BICUBIC)


def shift(img, rnd):
    dx, dy = rnd.choice([-1, 0, 1]), rnd.choice([-1, 0, 1])
    return img.transform(img.size, Image.AFFINE, (1, 0, dx, 0, 1, dy), resample=Image.NEAREST)


def screenshot(img, rnd, n):
    """Пост в ленте мессенджера -> скриншот -> неаккуратное кадрирование обратно."""
    w, h = img.size
    pad, bar = 40, 70
    canvas = Image.new("RGB", (w + 2 * pad, h + 2 * pad + bar), (23, 33, 43))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([pad - 12, bar - 10, w + pad + 12, h + bar + 2 * pad - 30], 18, fill=(36, 47, 61))
    d.text((pad, 22), f"Переслано от  user_{rnd.randint(1000, 9999)}", font=ImageFont.truetype(SANS, 24), fill=(110, 180, 245))
    canvas.paste(img, (pad, bar))
    d.text((w + pad - 70, h + bar + 8), f"{rnd.randint(0, 23):02d}:{rnd.randint(0, 59):02d}", font=ImageFont.truetype(SANS, 20), fill=(130, 150, 170))
    m = rnd.randint(8, 26)
    crop = canvas.crop((pad - m, bar - m - rnd.randint(0, 30), pad + w + m, bar + h + m))
    return crop.resize((w, h), Image.BICUBIC)


def deep_fry(img, strength):
    img = ImageEnhance.Color(img).enhance(1 + 0.06 * strength)
    img = ImageEnhance.Contrast(img).enhance(1 + 0.025 * strength)
    return img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=int(40 * strength), threshold=3))


def main():
    OUT.mkdir(exist_ok=True)
    rnd = random.Random(1843)
    img = meme_caption(Image.open(SRC).convert("RGB"))

    for i in range(1, 1001):
        if i in SCREENSHOTS:
            img = screenshot(img, rnd, i)
        if rnd.random() < 0.3:
            img = resize_roundtrip(img, rnd)
        if rnd.random() < 0.5:
            img = shift(img, rnd)
        if i % 8 == 0:
            img = img.filter(ImageFilter.UnsharpMask(radius=1, percent=35, threshold=4))
        if i > 300 and i % 20 == 0:
            img = deep_fry(img, min(1.0, (i - 300) / 500))
        img = jpeg(img, rnd.randint(35, 75) if i < 300 else rnd.randint(20, 55))
        if i in SNAPSHOTS:
            n = SNAPSHOTS.index(i) + 1
            framed(img, i).save(OUT / f"{n:02d}_repost_{i:04d}.png")
            print("repost", i)

    sheet()


def framed(img, i):
    """Работа для слайда: кадр на тёмном поле с подписью номера репоста."""
    pad, foot = 50, 70
    canvas = Image.new("RGB", (img.width + 2 * pad, img.height + pad + foot), (12, 12, 12))
    canvas.paste(img, (pad, pad))
    d = ImageDraw.Draw(canvas)
    mono = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 22)
    d.text((pad, img.height + pad + 22), f"репост №{i}", font=mono, fill=(235, 235, 235))
    right = "/ 1000"
    d.text((img.width + pad - d.textlength(right, font=mono), img.height + pad + 22), right, font=mono, fill=(120, 120, 120))
    return canvas


def sheet():
    ims = [Image.open(p) for p in sorted(OUT.glob("0[1-5]_repost_*.png"))]
    w, h = ims[0].size
    g, k = 24, 0.5
    tw, th = int(w * k), int(h * k)
    s = Image.new("RGB", (3 * tw + 4 * g, 2 * th + 3 * g), (12, 12, 12))
    for im, (c, r) in zip(ims, [(0, 0), (1, 0), (2, 0), (0.5, 1), (1.5, 1)]):
        s.paste(im.resize((tw, th)), (int(g + c * (tw + g)), g + r * (th + g)))
    s.save(OUT / "all_in_one.png")


if __name__ == "__main__":
    main()
