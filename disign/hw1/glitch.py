"""Серия «Распознано»: 5 стадий разрушения лица на part1_modern.jpg.

Запуск: .venv/bin/python glitch.py  ->  результат в папке series/
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC = Path("part1_modern.jpg")
OUT = Path("series")
FONT_PATH = "/System/Library/Fonts/Menlo.ttc"

FACE = (496, 148, 690, 352)       # x0, y0, x1, y1 рамки распознавания
FIGURE = (330, 110, 820, 733)     # героиня целиком

GREEN = (92, 242, 160)
RED = (255, 70, 70)

STAGES = [
    dict(match="94.8%", status="IDENTIFIED",      color=GREEN, rgb=2,  slices=0,  sort=None,     bend=0,  blocks=0,  mosaic=0,  jitter=0),
    dict(match="71.3%", status="PARTIAL MATCH",   color=GREEN, rgb=5,  slices=10, sort=None,     bend=6,  blocks=0,  mosaic=0,  jitter=6),
    dict(match="43.6%", status="LOW CONFIDENCE",  color=GREEN, rgb=9,  slices=18, sort="face",   bend=14, blocks=12, mosaic=0,  jitter=14),
    dict(match="12.1%", status="TRACKING UNSTABLE", color=RED, rgb=14, slices=30, sort="figure", bend=24, blocks=40, mosaic=0,  jitter=28),
    dict(match="--",    status="FACE NOT FOUND",  color=RED,   rgb=16, slices=40, sort="figure", bend=30, blocks=80, mosaic=22, jitter=0),
]


def remove_old_overlay(img):
    b, g, r = [img[..., i].astype(int) for i in range(3)]
    mask = ((g - r > 12) & (g - b > 0) & (g > 40)).astype(np.uint8)
    zone = np.zeros_like(mask)
    zone[60:140, 450:790] = 1
    x0, y0, x1, y1 = FACE
    zone[y0 - 6:y1 + 6, x0 - 6:x1 + 6] = 1
    zone[y0 + 6:y1 - 6, x0 + 6:x1 - 6] = 0
    mask = mask * zone * 255
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8), iterations=2)
    return cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)


def rgb_shift(img, d):
    if not d:
        return img
    out = img.copy()
    out[..., 2] = np.roll(img[..., 2], -d, axis=1)
    out[..., 0] = np.roll(img[..., 0], d, axis=1)
    return out


def scanlines(img, strength=0.12):
    out = img.astype(np.float32)
    out[::3] *= 1 - strength
    return out.clip(0, 255).astype(np.uint8)


def slice_shift(img, region, n, rng, max_dx=60):
    x0, y0, x1, y1 = region
    out = img.copy()
    for _ in range(n):
        h = rng.integers(2, 18)
        y = rng.integers(y0, y1 - h)
        dx = rng.integers(-max_dx, max_dx)
        out[y:y + h, x0:x1] = np.roll(img[y:y + h, x0:x1], dx, axis=1)
    return out


def pixel_sort(img, region, threshold=0.3):
    """Сортировка пикселей по яркости вертикальными отрезками — лицо «стекает»."""
    x0, y0, x1, y1 = region
    crop = img[y0:y1, x0:x1].copy()
    lum = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) / 255.0
    for x in range(crop.shape[1]):
        col, lcol = crop[:, x], lum[:, x]
        bright = lcol > threshold
        y = 0
        while y < len(col):
            if not bright[y]:
                y += 1
                continue
            start = y
            while y < len(col) and bright[y]:
                y += 1
            order = np.argsort(lcol[start:y])
            col[start:y] = col[start:y][order]
    img[y0:y1, x0:x1] = crop
    return img


def databend(img, region, n_bytes, rng):
    """Порча случайных байтов JPEG-потока внутри области."""
    if not n_bytes:
        return img
    x0, y0, x1, y1 = region
    crop = img[y0:y1, x0:x1]
    data = bytearray(cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes())
    sos = data.find(b"\xff\xda") + 20
    for _ in range(20):
        bent = data.copy()
        for _ in range(n_bytes):
            i = rng.integers(sos, len(bent) - 2)
            bent[i] = rng.integers(0, 255)
        dec = cv2.imdecode(np.frombuffer(bytes(bent), np.uint8), cv2.IMREAD_COLOR)
        if dec is not None and dec.shape == crop.shape:
            img[y0:y1, x0:x1] = dec
            return img
    return img


def block_displace(img, region, n, rng, size=16):
    x0, y0, x1, y1 = region
    out = img.copy()
    for _ in range(n):
        w, h = size * rng.integers(1, 4), size * rng.integers(1, 3)
        sx, sy = rng.integers(x0, x1 - w), rng.integers(y0, y1 - h)
        tx, ty = rng.integers(x0, x1 - w), rng.integers(y0, y1 - h)
        out[ty:ty + h, tx:tx + w] = img[sy:sy + h, sx:sx + w]
    return out


def mosaic(img, region, size):
    if not size:
        return img
    x0, y0, x1, y1 = region
    crop = img[y0:y1, x0:x1]
    small = cv2.resize(crop, (max(1, (x1 - x0) // size), max(1, (y1 - y0) // size)), interpolation=cv2.INTER_AREA)
    img[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
    return img


def draw_overlay(pil, st, idx, rng):
    d = ImageDraw.Draw(pil)
    big = ImageFont.truetype(FONT_PATH, 22)
    small = ImageFont.truetype(FONT_PATH, 14)
    c = st["color"]
    x0, y0, x1, y1 = FACE
    j = st["jitter"]
    if j:
        dx, dy = rng.integers(-j, j), rng.integers(-j // 2, j // 2 + 1)
        x0, x1, y0, y1 = x0 + dx, x1 + dx, y0 + dy, y1 + dy

    if st["status"] == "FACE NOT FOUND":
        for x in range(FACE[0], FACE[2], 14):
            d.line([(x, FACE[1]), (x + 7, FACE[1])], fill=c, width=2)
            d.line([(x, FACE[3]), (x + 7, FACE[3])], fill=c, width=2)
        for y in range(FACE[1], FACE[3], 14):
            d.line([(FACE[0], y), (FACE[0], y + 7)], fill=c, width=2)
            d.line([(FACE[2], y), (FACE[2], y + 7)], fill=c, width=2)
    else:
        d.rectangle([x0, y0, x1, y1], outline=c, width=2)
        k = 18
        for cx, cy, sx, sy in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
            d.line([(cx, cy), (cx + k * sx, cy)], fill=c, width=4)
            d.line([(cx, cy), (cx, cy + k * sy)], fill=c, width=4)

    tx, ty = FACE[0] - 36, FACE[1] - 74
    d.text((tx, ty), "TARGET: NEVA_PASSENGER01", font=big, fill=c)
    d.text((tx, ty + 28), f"MATCH: {st['match']}", font=big, fill=c)
    sx, sy = FACE[0], FACE[3] + 8
    d.rectangle([sx - 4, sy - 2, sx + 9 * len(st["status"]) + 4, sy + 18], fill=(0, 0, 0))
    d.text((sx, sy), st["status"], font=small, fill=c)

    d.rectangle([12, 696, 362, 720], fill=(0, 0, 0))
    d.text((18, 700), f"CAM_07  NEVSKY PR. 25  2026-10-06 13:22:4{idx}", font=small, fill=(230, 230, 230))
    d.text((960, 18), f"0{idx}/05", font=small, fill=(230, 230, 230))
    return pil


def main():
    OUT.mkdir(exist_ok=True)
    base = remove_old_overlay(cv2.imread(str(SRC)))
    cv2.imwrite(str(OUT / "00_clean.jpg"), base)
    H, W = base.shape[:2]
    whole = (0, 0, W, H)

    for idx, st in enumerate(STAGES, 1):
        rng = np.random.default_rng(idx * 7)
        img = base.copy()

        img = databend(img, FACE if idx < 5 else FIGURE, st["bend"], rng)
        if st["sort"]:
            region = FACE if st["sort"] == "face" else FIGURE
            img = pixel_sort(img, region, threshold=0.45 - idx * 0.06)
        img = mosaic(img, FACE, st["mosaic"])
        img = block_displace(img, FIGURE, st["blocks"], rng)
        img = slice_shift(img, FIGURE, st["slices"], rng, max_dx=20 + idx * 18)
        if idx == 5:
            img = slice_shift(img, whole, 8, rng, max_dx=30)
        img = rgb_shift(img, st["rgb"])
        img = scanlines(img, 0.08 + idx * 0.02)

        pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        pil = draw_overlay(pil, st, idx, rng)
        path = OUT / f"0{idx}_{st['status'].lower().replace(' ', '_')}.png"
        pil.save(path)
        print(path)


if __name__ == "__main__":
    main()
