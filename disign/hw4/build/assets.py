"""Процедурные иллюстрации иллюминаторов: ночной вид сверху в разные эпохи IT.
Только PIL, без numpy."""
import math, random
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont

N = 900  # размер квадрата с видом


def _bezier(pts, steps=60):
    """Catmull-Rom сплайн по точкам."""
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(pts[-1])
    return out


# --- условная география (одинаковая во всех иллюминаторах) -------------
RIVER = _bezier([(-40, 150), (180, 210), (400, 215), (620, 320), (940, 330)])
ROADS = [
    _bezier([(-40, 760), (240, 590), (500, 440), (940, 230)]),   # главный проспект
    _bezier([(310, -40), (370, 300), (460, 560), (520, 940)]),   # поперечная
    _bezier([(-40, 400), (300, 380), (680, 430), (940, 540)]),   # шоссе
    _bezier([(120, 940), (260, 760), (430, 700), (640, 700), (940, 640)]),
    _bezier([(640, -40), (640, 200), (700, 430), (760, 700), (800, 940)]),
]
INSTITUTE = (268, 470, 410, 560)  # условное здание-ориентир (одно и то же везде)
DC_POS = (745, 560, 835, 620)     # окраина: будущий дата-центр
VC = [(300, 440, 350, 475), (560, 395, 612, 430), (440, 640, 490, 676)]  # вычислительные центры
TOWERS = [(150, 330), (330, 250), (560, 560), (720, 380), (210, 640), (470, 150), (800, 250), (610, 790)]


def _near_river(x, y, m=38):
    for (rx, ry) in RIVER[::4]:
        if abs(rx - x) < m and abs(ry - y) < m:
            return True
    return False


def _points(seed=7, count=1500):
    rnd = random.Random(seed)
    pts = []
    tries = 0
    while len(pts) < count and tries < 60000:
        tries += 1
        mode = rnd.random()
        if mode < 0.55:
            road = rnd.choice(ROADS)
            bx, by = rnd.choice(road)
            x = bx + rnd.gauss(0, 26)
            y = by + rnd.gauss(0, 26)
        else:  # плотное ядро города
            x = rnd.gauss(430, 190)
            y = rnd.gauss(520, 170)
        if not (10 < x < N - 10 and 10 < y < N - 10):
            continue
        if _near_river(x, y):
            continue
        pts.append((x, y, rnd.random(), rnd.random()))
    return pts


PTS = _points()


def _base():
    im = Image.new("RGB", (N, N), (7, 11, 19))
    d = ImageDraw.Draw(im)
    # мягкая «подложка» города
    cityglow = Image.new("RGB", (N, N), (0, 0, 0))
    cd = ImageDraw.Draw(cityglow)
    cd.ellipse((130, 260, 800, 780), fill=(9, 14, 22))
    cityglow = cityglow.filter(ImageFilter.GaussianBlur(70))
    im = ImageChops.add(im, cityglow)
    d = ImageDraw.Draw(im)
    # река
    d.line(RIVER, fill=(11, 27, 48), width=78, joint="curve")
    d.line(RIVER, fill=(14, 35, 60), width=46, joint="curve")
    # улицы
    for r in ROADS:
        d.line(r, fill=(20, 28, 42), width=9, joint="curve")
        d.line(r, fill=(26, 36, 52), width=3, joint="curve")
    # сетка кварталов в ядре
    for k in range(-6, 14):
        x0 = 250 + k * 44
        d.line([(x0, 330), (x0 + 60, 760)], fill=(15, 21, 32), width=2)
    for k in range(0, 10):
        y0 = 340 + k * 44
        d.line([(230, y0), (780, y0 + 36)], fill=(15, 21, 32), width=2)
    # институт: контур и двор
    a, b, c, e = INSTITUTE
    d.rectangle(INSTITUTE, outline=(58, 66, 82), width=3)
    d.rectangle((a + 22, b + 20, c - 22, e - 20), outline=(34, 40, 52), width=2)
    return im


def _glow(layer, r=7, k=1.0):
    g = layer.filter(ImageFilter.GaussianBlur(r))
    if k != 1.0:
        g = g.point(lambda v: min(255, int(v * k)))
    return ImageChops.add(layer, g)


def _mix(c1, c2, t):
    return tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3))


WARM = (255, 186, 92)
HOT = (255, 226, 160)
COOL = (110, 220, 255)
WHITE = (235, 245, 255)


def era(i):
    """i = 0..4. Возвращает квадрат N×N: ночная карта с высоты."""
    base = _base()
    L = Image.new("RGB", (N, N), (0, 0, 0))   # светящиеся элементы
    d = ImageDraw.Draw(L)
    rnd = random.Random(100 + i)
    counts = [34, 80, 190, 560, 1300]
    cool_share = [0.0, 0.03, 0.12, 0.42, 0.62][i]
    n = counts[i]
    # окна и огни
    for k, (x, y, r1, r2) in enumerate(PTS[:n]):
        cool = r1 < cool_share
        col = _mix(COOL, WHITE, r2) if cool else _mix(WARM, HOT, r2)
        rad = 2.2 if i < 3 else 1.7 + 1.1 * r2
        if i == 4:
            rad = 1.4 + 1.0 * r2
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=col)
    a, b, c, e = INSTITUTE
    # окна института — тёплые (в 1950-е почти единственные)
    for x in range(a + 8, c - 8, 12):
        for y in (b + 6, e - 6):
            d.rectangle((x, y, x + 4, y + 3), fill=WARM)
    for y in range(b + 14, e - 12, 12):
        for x in (a + 6, c - 10):
            d.rectangle((x, y, x + 3, y + 4), fill=WARM)

    if i == 0:   # 1950-е: провода вдоль шоссе, радиомачта
        road = ROADS[2]
        pts = road[::2]
        d.line(pts, fill=(150, 112, 62), width=2)
        for (x, y) in road[::18]:
            d.line([(x, y - 7), (x, y + 7)], fill=(190, 140, 80), width=2)
        mx, my = 620, 470
        d.line([(mx, my), (mx, my - 46)], fill=(210, 210, 215), width=3)
        d.ellipse((mx - 5, my - 52, mx + 5, my - 42), fill=(255, 70, 60))
        for rr in (30, 55, 84):
            d.arc((mx - rr, my - 46 - rr, mx + rr, my - 46 + rr), 200, 340, fill=(120, 160, 190), width=2)
        # почтамт — отдельное тёплое окно
        d.rectangle((488, 520, 512, 534), fill=HOT)
    if i == 1:   # 1970-е: вычислительные центры и магистрали
        cs = []
        for (x0, y0, x1, y1) in VC:
            d.rectangle((x0, y0, x1, y1), fill=(40, 90, 110))
            for xx in range(x0 + 5, x1 - 4, 9):
                for yy in range(y0 + 5, y1 - 4, 9):
                    d.rectangle((xx, yy, xx + 3, yy + 3), fill=COOL if rnd.random() < 0.8 else WHITE)
            cs.append(((x0 + x1) // 2, (y0 + y1) // 2))
        d.line([cs[0], cs[1], cs[2], cs[0]], fill=(120, 200, 235), width=3)
        d.line([cs[0], (INSTITUTE[0] + 70, INSTITUTE[1] + 45)], fill=(255, 190, 110), width=2)
        for road in ROADS[:3]:
            d.line(road[::3], fill=(170, 120, 70), width=1)
    if i == 2:   # 1990-е: сотовые вышки, зоны покрытия, тарелки
        for (x, y) in TOWERS:
            d.polygon([(x, y - 12), (x - 7, y + 8), (x + 7, y + 8)], outline=WHITE, fill=(30, 60, 80))
            for rr in (40, 70):
                for ang in range(0, 360, 24):
                    a0 = math.radians(ang)
                    d.arc((x - rr, y - rr, x + rr, y + rr), ang, ang + 10, fill=(80, 170, 210), width=2)
        for (x, y) in [(388, 525), (700, 600), (190, 450), (600, 380)]:
            d.arc((x - 9, y - 9, x + 9, y + 9), 200, 340, fill=WHITE, width=3)
            d.line([(x, y), (x + 5, y - 9)], fill=WHITE, width=2)
        for (x0, y0, x1, y1) in VC:
            d.rectangle((x0, y0, x1, y1), outline=(80, 150, 180), width=2)
    if i == 3:   # 2000–2010-е: оптоволокно, дата-центр, смартфоны
        for road in ROADS:
            d.line(road, fill=(40, 120, 150), width=3)
        for k in range(-2, 12):
            x0 = 250 + k * 44
            d.line([(x0, 330), (x0 + 60, 760)], fill=(24, 70, 92), width=1)
        for k in range(0, 10):
            y0 = 340 + k * 44
            d.line([(230, y0), (780, y0 + 36)], fill=(24, 70, 92), width=1)
        x0, y0, x1, y1 = DC_POS
        d.rectangle((x0, y0, x1, y1), fill=(24, 60, 70), outline=COOL, width=3)
        for xx in range(x0 + 6, x1 - 4, 10):
            for yy in range(y0 + 6, y1 - 4, 8):
                d.rectangle((xx, yy, xx + 3, yy + 2), fill=(90, 255, 170))
        d.line([(x0, (y0 + y1) // 2), (610, 470)], fill=COOL, width=4)
        for k in range(26):  # импульсы трафика на линиях
            road = rnd.choice(ROADS)
            j = rnd.randrange(0, len(road) - 6)
            d.line([road[j], road[j + 5]], fill=WHITE, width=4)
        for (x, y) in TOWERS:
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=WHITE)
            d.arc((x - 24, y - 24, x + 24, y + 24), 210, 330, fill=(90, 200, 240), width=2)
    if i == 4:   # 2020-е и дальше: сеть, дроны, «ядро ИИ»
        nodes = [(p[0], p[1]) for p in PTS[:1450:36]]
        for k in range(75):
            p, q = rnd.sample(nodes, 2)
            mx = (p[0] + q[0]) / 2 + rnd.uniform(-70, 70)
            my = (p[1] + q[1]) / 2 - abs(p[0] - q[0]) * 0.28 - rnd.uniform(0, 40)
            curve = []
            for t in range(0, 21):
                tt = t / 20
                curve.append(((1 - tt) ** 2 * p[0] + 2 * (1 - tt) * tt * mx + tt * tt * q[0],
                              (1 - tt) ** 2 * p[1] + 2 * (1 - tt) * tt * my + tt * tt * q[1]))
            d.line(curve, fill=_mix((20, 70, 100), (90, 190, 225), rnd.random()), width=1)
        for road in ROADS:
            d.line(road, fill=(60, 170, 210), width=3)
        x0, y0, x1, y1 = DC_POS
        d.rectangle((x0, y0, x1, y1), fill=(24, 60, 70), outline=COOL, width=3)
        for xx in range(x0 + 6, x1 - 4, 10):
            for yy in range(y0 + 6, y1 - 4, 8):
                d.rectangle((xx, yy, xx + 3, yy + 2), fill=(90, 255, 170))
        cx, cy = 440, 515
        for rr, wd in ((34, 4), (58, 2), (84, 2)):
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(190, 245, 255), width=wd)
        d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=WHITE)
        for k in range(22):  # дроны со следами
            x, y = rnd.uniform(120, 780), rnd.uniform(160, 760)
            ang = rnd.uniform(0, 6.28)
            d.line([(x, y), (x - 40 * math.cos(ang), y - 40 * math.sin(ang))], fill=(80, 150, 190), width=2)
            d.line([(x - 6, y), (x + 6, y)], fill=WHITE, width=3)
            d.line([(x, y - 6), (x, y + 6)], fill=WHITE, width=3)
    L = _glow(L, 5, 0.9)
    if i >= 3:
        L = _glow(L, 14, 0.45)
    im = ImageChops.add(base, L)
    return im


def under(i):
    """Подземный слой (виден под углом): кабельные трассы и залы."""
    im = Image.new("RGB", (N, N), (6, 14, 24))
    d = ImageDraw.Draw(im)
    for k in range(0, N, 45):
        d.line([(k, 0), (k, N)], fill=(10, 22, 36), width=1)
        d.line([(0, k), (N, k)], fill=(10, 22, 36), width=1)
    cols = [(140, 100, 60), (150, 120, 80), (80, 160, 200), (80, 230, 255), (140, 255, 235)][i]
    wd = [2, 3, 3, 4, 4][i]
    nroad = [1, 3, 3, 5, 5][i]
    L = Image.new("RGB", (N, N), (0, 0, 0))
    ld = ImageDraw.Draw(L)
    for road in ROADS[:nroad]:
        for off in ([0] if i < 1 else [-6, 6]):
            ld.line([(x + off, y + off) for (x, y) in road], fill=cols, width=wd)
    if i >= 1:
        for (x0, y0, x1, y1) in VC:
            ld.rectangle((x0, y0, x1, y1), outline=cols, width=2)
    if i >= 3:
        x0, y0, x1, y1 = DC_POS
        for xx in range(x0, x1, 12):
            ld.rectangle((xx, y0, xx + 6, y1), outline=cols, width=1)
    if i == 4:
        for xx in range(170, 760, 33):
            ld.line([(xx, 330), (xx + 40, 760)], fill=(40, 120, 150), width=1)
    L = _glow(L, 5, 1.0)
    return ImageChops.add(im, L)


# --- иллюминатор целиком ---------------------------------------------
_F_MENLO = "/System/Library/Fonts/Menlo.ttc"


def wing_and_glass(sq, size):
    """Накладывает крыло, виньетку, блики. Возвращает RGBA квадрат size×size с круглой маской."""
    im = sq.resize((size, size), Image.LANCZOS).convert("RGB")
    s = size / 900.0
    # крыло в нижнем правом углу + габаритный огонь
    wing = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wing)
    wd.polygon([(size * 0.55, size * 1.02), (size * 1.02, size * 0.50), (size * 1.02, size * 1.02)], fill=(58, 62, 70, 255))
    wd.polygon([(size * 0.55, size * 1.02), (size * 1.02, size * 0.50), (size * 1.02, size * 0.56), (size * 0.66, size * 1.02)], fill=(92, 98, 108, 255))
    wd.line([(size * 0.60, size * 0.99), (size * 0.99, size * 0.56)], fill=(120, 126, 136, 255), width=max(1, int(3 * s)))
    wing = wing.filter(ImageFilter.GaussianBlur(0.8 * s))
    im.paste(wing, (0, 0), wing)
    glow = Image.new("RGB", (size, size), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    px, py = size * 0.945, size * 0.55
    gd.ellipse((px - 9 * s, py - 9 * s, px + 9 * s, py + 9 * s), fill=(255, 60, 50))
    glow = glow.filter(ImageFilter.GaussianBlur(10 * s))
    im = ImageChops.add(im, glow.point(lambda v: min(255, v * 2)))
    ImageDraw.Draw(im).ellipse((px - 4 * s, py - 4 * s, px + 4 * s, py + 4 * s), fill=(255, 190, 170))
    # лёгкая дымка у краёв (облака)
    haze = Image.new("L", (size, size), 0)
    hd = ImageDraw.Draw(haze)
    hd.ellipse((-size * 0.25, -size * 0.25, size * 0.35, size * 0.2), fill=70)
    hd.ellipse((size * 0.7, -size * 0.2, size * 1.2, size * 0.25), fill=55)
    haze = haze.filter(ImageFilter.GaussianBlur(40 * s))
    im = Image.composite(Image.new("RGB", (size, size), (120, 140, 165)), im, haze.point(lambda v: v // 2))
    # виньетка
    vg = Image.new("L", (size, size), 0)
    ImageDraw.Draw(vg).ellipse((size * 0.04, size * 0.04, size * 0.96, size * 0.96), fill=255)
    vg = vg.filter(ImageFilter.GaussianBlur(size * 0.06))
    im = ImageChops.multiply(im, Image.merge("RGB", [vg.point(lambda v: 130 + v * 125 // 255)] * 3))
    # блики стекла
    gl = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gld = ImageDraw.Draw(gl)
    gld.polygon([(size * 0.10, size * 0.30), (size * 0.38, size * 0.04), (size * 0.48, size * 0.04), (size * 0.12, size * 0.40)], fill=(255, 255, 255, 38))
    gld.polygon([(size * 0.55, size * 0.96), (size * 0.88, size * 0.64), (size * 0.92, size * 0.70), (size * 0.62, size * 0.98)], fill=(255, 255, 255, 22))
    im = im.convert("RGBA")
    im.alpha_composite(gl)
    mask = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 2 - 1, size * 2 - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    im.putalpha(mask)
    return im


def porthole(sq, glass_px=1280, red=(176, 24, 30), shade=True):
    """Рамка-иллюминатор: красное кольцо Ø800 мм, стекло Ø640 мм (2000 px/м)."""
    outer = int(glass_px * 800 / 640)
    pad = int(outer * 0.12)
    canvas = Image.new("RGBA", (outer + pad * 2, outer + pad * 2), (0, 0, 0, 0))
    cx = cy = canvas.width // 2
    SS = 2
    if shade:   # тень на стене
        sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((cx - outer // 2 + 8, cy - outer // 2 + 20, cx + outer // 2 + 8, cy + outer // 2 + 20), fill=(0, 0, 0, 170))
        sh = sh.filter(ImageFilter.GaussianBlur(pad * 0.35))
        canvas.alpha_composite(sh)
    # кольцо с «шлифованным» направленным светом
    ring = Image.new("RGBA", (outer * SS, outer * SS), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    R = outer * SS // 2
    rr = random.Random(3)
    for step in range(R, int(R * 0.77), -1):
        k = (R - step) / (R * 0.23)
        lum = 0.82 + 0.18 * math.sin(k * math.pi) + rr.uniform(-0.03, 0.03)
        col = tuple(int(c * lum) for c in red)
        rd.ellipse((R - step, R - step, R + step, R + step), fill=col + (255,), outline=None)
    # направленный свет сверху-слева
    lg = Image.new("RGBA", ring.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lg)
    ld.pieslice((0, 0, R * 2 - 1, R * 2 - 1), 190, 285, fill=(255, 255, 255, 60))
    ld.pieslice((0, 0, R * 2 - 1, R * 2 - 1), 10, 105, fill=(0, 0, 0, 70))
    lg = lg.filter(ImageFilter.GaussianBlur(R * 0.06))
    hole = Image.new("L", ring.size, 0)
    ImageDraw.Draw(hole).ellipse((R - int(R * 0.77), R - int(R * 0.77), R + int(R * 0.77), R + int(R * 0.77)), fill=255)
    outerm = Image.new("L", ring.size, 0)
    ImageDraw.Draw(outerm).ellipse((0, 0, R * 2 - 1, R * 2 - 1), fill=255)
    ringmask = ImageChops.subtract(outerm, hole)
    lg.putalpha(ImageChops.multiply(lg.getchannel("A"), ringmask))
    ring.alpha_composite(lg)
    # болты
    for k in range(12):
        ang = k * math.pi / 6
        bx = R + math.cos(ang) * R * 0.885
        by = R + math.sin(ang) * R * 0.885
        br = R * 0.026
        rd2 = ImageDraw.Draw(ring)
        rd2.ellipse((bx - br - 2, by - br - 2, bx + br + 2, by + br + 2), fill=(96, 12, 16, 255))
        rd2.ellipse((bx - br, by - br, bx + br, by + br), fill=(188, 192, 198, 255))
        rd2.ellipse((bx - br * 0.55, by - br * 0.75, bx + br * 0.2, by - br * 0.1), fill=(238, 240, 244, 255))
    # внутренняя фаска-стальная окантовка
    ri = int(R * 0.77)
    rd2.ellipse((R - ri - 10, R - ri - 10, R + ri + 10, R + ri + 10), outline=(150, 154, 162, 255), width=14)
    rd2.ellipse((R - ri + 2, R - ri + 2, R + ri - 2, R + ri - 2), outline=(40, 42, 48, 255), width=8)
    ring = ring.resize((outer, outer), Image.LANCZOS)
    # стекло
    glass = wing_and_glass(sq, glass_px)
    canvas.alpha_composite(ring, (cx - outer // 2, cy - outer // 2))
    canvas.alpha_composite(glass, (cx - glass_px // 2, cy - glass_px // 2))
    return canvas


def plaque(text, w=520, h=150):
    im = Image.new("RGBA", (w + 30, h + 30), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((15, 22, w + 15, h + 22), 10, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((15, 15, w + 15, h + 15), 10, fill=(176, 180, 188, 255), outline=(222, 225, 230, 255), width=3)
    d.rounded_rectangle((15, 15, w + 15, h // 2 + 15), 10, fill=(190, 194, 202, 255))
    f = ImageFont.truetype(_F_MENLO, int(h * 0.50), index=1)
    d.text((w // 2 + 15, h // 2 + 18), text, font=f, fill=(40, 42, 48, 255), anchor="mm")
    for (x, y) in ((38, 38), (w - 8, 38), (38, h - 8), (w - 8, h - 8)):
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(110, 114, 122, 255))
    return im


if __name__ == "__main__":
    import os
    os.makedirs("gen", exist_ok=True)
    for i in range(5):
        era(i).save(f"gen/era{i}.png")
        under(i).save(f"gen/under{i}.png")
    print("ok")
