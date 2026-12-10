import math, random
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont, ImageEnhance
import assets

PXM = 500            # пикселей на метр в текстуре стены
WALL_L, WALL_H = 8.0, 3.0
ERAS = ["1950-е", "1970-е", "1990-е", "2010-е", "2020-е"]
FONT_BRADLEY = "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf"
FONT_MENLO = "/System/Library/Fonts/Menlo.ttc"

_cache = {}


def era_img(i):
    if ("e", i) not in _cache:
        _cache[("e", i)] = assets.era(i)
    return _cache[("e", i)]


def under_img(i):
    if ("u", i) not in _cache:
        _cache[("u", i)] = assets.under(i)
    return _cache[("u", i)]


def porthole_img(i, **kw):
    key = ("p", i, tuple(sorted(kw.items())))
    if key not in _cache:
        _cache[key] = assets.porthole(era_img(i), **kw)
    return _cache[key]


def plaque_img(i):
    if ("pl", i) not in _cache:
        _cache[("pl", i)] = assets.plaque(ERAS[i])
    return _cache[("pl", i)]


def chalk_board(w_m=0.9, h_m=0.42, px=2000):
    W, H = int(w_m * px), int(h_m * px)
    im = Image.new("RGBA", (W + 60, H + 60), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((30, 44, W + 34, H + 50), fill=(0, 0, 0, 160))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im)
    d.rectangle((30, 30, W + 30, H + 30), fill=(150, 154, 160, 255))
    d.rectangle((52, 52, W + 8, H + 8), fill=(30, 34, 33, 255))
    rr = random.Random(5)
    for _ in range(900):
        x, y = rr.randint(60, W), rr.randint(60, H)
        d.point((x, y), fill=(70, 76, 74, 255))
    f = ImageFont.truetype(FONT_BRADLEY, int(H * 0.30))
    f2 = ImageFont.truetype(FONT_BRADLEY, int(H * 0.2))
    d.text((W // 2 + 30, int(H * 0.34)), "что будет видно", font=f2, fill=(232, 232, 226, 235), anchor="mm")
    d.text((W // 2 + 30, int(H * 0.66)), "в 2050?  →", font=f, fill=(255, 236, 170, 245), anchor="mm")
    return im


def wall_texture(brightness=1.0, show_plaques=True):
    tex = Image.new("RGBA", (int(WALL_L * PXM), int(WALL_H * PXM)), (0, 0, 0, 0))
    for i in range(5):
        ph = porthole_img(i)
        if brightness != 1.0:
            rgb = ImageEnhance.Brightness(ph.convert("RGB")).enhance(brightness)
            ph2 = rgb.convert("RGBA")
            ph2.putalpha(ph.getchannel("A"))
            ph = ph2
        k = 0.25
        phs = ph.resize((int(ph.width * k), int(ph.height * k)), Image.LANCZOS)
        cx = int((0.8 + 1.6 * i) * PXM)
        cy = int((WALL_H - 1.5) * PXM)
        tex.alpha_composite(phs, (cx - phs.width // 2, cy - phs.height // 2))
        if show_plaques:
            pl = plaque_img(i)
            pls = pl.resize((int(pl.width * 0.25), int(pl.height * 0.25)), Image.LANCZOS)
            py = int((WALL_H - 0.92) * PXM)
            tex.alpha_composite(pls, (cx - pls.width // 2, py - pls.height // 2))
    cb = chalk_board()
    cbs = cb.resize((int(cb.width * 0.25), int(cb.height * 0.25)), Image.LANCZOS)
    cx = int((0.8 + 1.6 * 4) * PXM)
    cy = int((WALL_H - 0.45) * PXM)
    tex.alpha_composite(cbs, (cx - cbs.width // 2, cy - cbs.height // 2 + 20))
    return tex


# --- гомография -----------------------------------------------------
def _solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    x = [0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def coeffs(dst, src):
    """PIL: для пикселя результата (x,y) -> пиксель источника. dst/src — 4 пары точек."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return _solve(A, b)


def warp(tex, quad_dst, size, tex_box=None):
    """quad_dst: образы углов TL,TR,BR,BL текстуры (или tex_box) в системе результата."""
    w, h = tex.size
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    c = coeffs(quad_dst, src)
    return tex.transform(size, Image.PERSPECTIVE, c, Image.BILINEAR)


def _photo(n, k=4):
    im = Image.open(f"photo{n}.png").convert("RGB")
    im = im.resize((im.width * k, im.height * k), Image.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=3, percent=70, threshold=2))


def _screen_add(base, ov, k=1.0):
    rgb = Image.new("RGB", ov.size, (0, 0, 0))
    rgb.paste(ov.convert("RGB"), (0, 0), ov.getchannel("A"))
    g1 = rgb.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.9 * k))
    g2 = rgb.filter(ImageFilter.GaussianBlur(60)).point(lambda v: int(v * 1.1 * k))
    out = ImageChops.add(base, g1)
    return ImageChops.add(out, g2)


QUAD1 = [(228, 116), (321, 24), (303, 349), (227, 226)]


def compose1(brightness=1.0, ambient=1.0, plaques=True, k=4):
    base = _photo(1, k)
    if ambient != 1.0:
        base = ImageEnhance.Brightness(base).enhance(ambient)
    tex = wall_texture(brightness, plaques)
    ov = warp(tex, [(x * k, y * k) for x, y in QUAD1], base.size)
    out = base.convert("RGBA")
    out.alpha_composite(ov)
    out = _screen_add(out.convert("RGB"), ov, brightness)
    return out


def compose3(brightness=1.0, ambient=1.0, k=4):
    base = _photo(3, k)
    if ambient != 1.0:
        base = ImageEnhance.Brightness(base).enhance(ambient)
    tex = wall_texture(brightness, True)
    u0 = 5.2
    sub = tex.crop((int(u0 * PXM), 0, tex.width, tex.height))
    quad = [(335, 1), (390, -202), (390, 188), (335, 181)]
    ov = warp(sub, [(x * k, y * k) for x, y in quad], base.size)
    out = base.convert("RGBA")
    # отражение в полу
    yb = 186 * k
    H = base.height
    refl = ov.transpose(Image.FLIP_TOP_BOTTOM)
    dy = 2 * yb - (H - 1)
    canvas = Image.new("RGBA", base.size, (0, 0, 0, 0))
    canvas.alpha_composite(refl, (0, dy)) if dy >= 0 else canvas.paste(refl, (0, dy))
    # маска: только пол ниже линии
    m = Image.new("L", base.size, 0)
    ImageDraw.Draw(m).rectangle((0, yb + 6, base.width, H), fill=255)
    canvas = canvas.filter(ImageFilter.GaussianBlur(7))
    a = ImageChops.multiply(canvas.getchannel("A"), m).point(lambda v: int(v * 0.42))
    canvas.putalpha(a)
    out.alpha_composite(canvas)
    out.alpha_composite(ov)
    out = _screen_add(out.convert("RGB"), ov, brightness)
    refl_rgb = Image.new("RGB", base.size, (0, 0, 0))
    refl_rgb.paste(canvas.convert("RGB"), (0, 0), canvas.getchannel("A"))
    out = ImageChops.add(out, refl_rgb.filter(ImageFilter.GaussianBlur(30)).point(lambda v: int(v * 0.8)))
    return out


# --- крупный план ---------------------------------------------------
def corten_patch(w, h, seed=2, lit=True):
    rr = random.Random(seed)
    im = Image.new("RGB", (w, h), (80, 46, 32))
    d = ImageDraw.Draw(im)
    for _ in range(int(w * h / 90)):
        x, y = rr.randint(0, w - 1), rr.randint(0, h - 1)
        v = rr.randint(-14, 14)
        d.point((x, y), fill=(80 + v, 46 + v // 2, 32 + v // 3))
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    L = Image.new("RGB", (w, h), (0, 0, 0))
    ld = ImageDraw.Draw(L)
    d = ImageDraw.Draw(im)
    step = 64
    for gy in range(40, h - 40, step):
        for gx in range(40, w - 40, step):
            on = rr.random() < 0.34
            hw, hh = 9, 15
            d.rectangle((gx - hw, gy - hh, gx + hw, gy + hh), fill=(10, 8, 8))
            if on and lit:
                ld.rectangle((gx - hw, gy - hh, gx + hw, gy + hh), fill=(255, 226, 170))
            else:
                ld.rectangle((gx - hw, gy - hh, gx + hw, gy + hh), fill=(34, 28, 24))
    G = L.filter(ImageFilter.GaussianBlur(9))
    im.paste(L, (0, 0), L.convert("L").point(lambda v: 255 if v > 90 else 0))
    im = ImageChops.add(im, G.point(lambda v: int(v * 0.5)))
    return im


def closeup(i=3, w=1900, h=1650):
    """Крупный план детали: иллюминатор на корте-стали + шильдик."""
    bg = corten_patch(w, h).convert("RGBA")
    ph = porthole_img(i)
    k = 0.82
    ph = ph.resize((int(ph.width * k), int(ph.height * k)), Image.LANCZOS)
    px, py = (w - ph.width) // 2, -40
    bg.alpha_composite(ph, (px, py))
    pl = plaque_img(i)
    bg.alpha_composite(pl, ((w - pl.width) // 2, h - pl.height - 20))
    out = bg.convert("RGB")
    g = Image.new("RGB", out.size, (0, 0, 0))
    g.paste(ph.convert("RGB"), (px, py), ph.getchannel("A"))
    g = g.filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * 0.45))
    return ImageChops.add(out, g)


def _shift_crop(im, size, dx, dy, zoom=1.25):
    n = int(size * zoom)
    big = im.resize((n, n), Image.LANCZOS)
    ox = (n - size) // 2 + dx
    oy = (n - size) // 2 + dy
    return big.crop((ox, oy, ox + size, oy + size))


def glass_content(i=3, shift=0, size=1280):
    """Содержимое стекла под углом: слои смещаются по-разному (параллакс)."""
    sf = _shift_crop(era_img(i), size, -shift, 0)
    un = _shift_crop(under_img(i), size, shift, 0)
    # слой «подземный» виден только сбоку: доля яркости растёт с углом
    k = min(1.0, abs(shift) / 70.0)
    un = ImageEnhance.Brightness(un).enhance(0.05 + 0.85 * k)
    sf = ImageEnhance.Brightness(sf).enhance(1.0 - 0.25 * k)
    return ImageChops.add(un, sf)


def angled(i=3, angle=52):
    """Иллюминатор, увиденный под углом: рамка сжата по ширине, слои смещены."""
    sq = glass_content(i, shift=int(95 * math.tan(math.radians(angle)) / 1.4))
    ph = assets.porthole(sq)
    sx = math.cos(math.radians(angle))
    return ph.resize((int(ph.width * sx), ph.height), Image.LANCZOS)


if __name__ == "__main__":
    compose1().save("gen/v1.png")
    compose3().save("gen/v3.png")
    closeup().save("gen/close.png")
    angled().save("gen/angled.png")
    print("ok")
