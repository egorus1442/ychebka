import math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 2
LW, LH = 1280, 720
W, H = LW * S, LH * S

SUP = "/System/Library/Fonts/Supplemental/"
FONTS = {
    "sans": (SUP + "Arial.ttf", 0),
    "bold": (SUP + "Arial Bold.ttf", 0),
    "ital": (SUP + "Arial Italic.ttf", 0),
    "mono": ("/System/Library/Fonts/Menlo.ttc", 0),
    "monob": ("/System/Library/Fonts/Menlo.ttc", 1),
    "monb": ("/System/Library/Fonts/Menlo.ttc", 1),
    "hand": (SUP + "Bradley Hand Bold.ttf", 0),
    "note": ("/System/Library/Fonts/Noteworthy.ttc", 0),
    "condb": (SUP + "Arial Narrow Bold.ttf", 0),
}
_fc = {}


def font(name, size):
    key = (name, size)
    if key not in _fc:
        p, i = FONTS[name]
        _fc[key] = ImageFont.truetype(p, int(round(size * S)), index=i)
    return _fc[key]


THEMES = {
    "dark": dict(bg=(16, 17, 20), fg=(238, 238, 236), mute=(150, 152, 160), acc=(226, 44, 50), line=(70, 72, 80), card=(28, 30, 35)),
    "paper": dict(bg=(243, 240, 232), fg=(28, 28, 30), mute=(108, 106, 100), acc=(184, 26, 32), line=(150, 146, 136), card=(232, 228, 218)),
}


class P:
    def __init__(self, theme="dark"):
        self.t = THEMES[theme]
        self.theme = theme
        self.im = Image.new("RGB", (W, H), self.t["bg"])
        self.d = ImageDraw.Draw(self.im)

    # --- примитивы ---
    def c(self, k):
        return self.t[k] if isinstance(k, str) and k in self.t else k

    def rect(self, x, y, w, h, fill=None, outline=None, width=1, r=0):
        f, o = self.c(fill), self.c(outline)
        box = (x * S, y * S, (x + w) * S, (y + h) * S)
        if r:
            self.d.rounded_rectangle(box, r * S, fill=f, outline=o, width=int(width * S))
        else:
            self.d.rectangle(box, fill=f, outline=o, width=int(width * S))

    def line(self, pts, fill="fg", width=1, dash=None):
        col = self.c(fill)
        pts = [(x * S, y * S) for x, y in pts]
        if dash is None:
            self.d.line(pts, fill=col, width=max(1, int(width * S)), joint="curve")
        else:
            on, off = dash
            for a, b in zip(pts[:-1], pts[1:]):
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                if L == 0:
                    continue
                ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
                pos = 0
                while pos < L:
                    e = min(L, pos + on * S)
                    self.d.line([(a[0] + ux * pos, a[1] + uy * pos), (a[0] + ux * e, a[1] + uy * e)], fill=col, width=max(1, int(width * S)))
                    pos += (on + off) * S

    def ellipse(self, cx, cy, rx, ry=None, fill=None, outline=None, width=1):
        ry = rx if ry is None else ry
        self.d.ellipse(((cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S), fill=self.c(fill), outline=self.c(outline), width=int(width * S))

    def poly(self, pts, fill=None, outline=None, width=1):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=self.c(fill), outline=self.c(outline))
        if outline and width > 1:
            self.line(pts + [pts[0]], outline, width)

    def wrap(self, s, f, w):
        lines = []
        for para in s.split("\n"):
            words = para.split(" ")
            cur = ""
            for wd in words:
                t = (cur + " " + wd).strip()
                if f.getlength(t) <= w * S or not cur:
                    cur = t
                else:
                    lines.append(cur)
                    cur = wd
            lines.append(cur)
        return lines

    def text(self, x, y, s, size=16, fnt="sans", fill="fg", anchor="l", w=None, lh=1.35):
        f = font(fnt, size)
        col = self.c(fill)
        lines = self.wrap(s, f, w) if w else s.split("\n")
        yy = y
        for ln in lines:
            if anchor == "l":
                self.d.text((x * S, yy * S), ln, font=f, fill=col)
            elif anchor == "c":
                self.d.text((x * S, yy * S), ln, font=f, fill=col, anchor="ma")
            else:
                self.d.text((x * S, yy * S), ln, font=f, fill=col, anchor="ra")
            yy += size * lh
        return yy

    def text_h(self, s, size, fnt, w, lh=1.35):
        return len(self.wrap(s, font(fnt, size), w)) * size * lh

    def image(self, im, x, y, w, h, mode="cover", focus=(0.5, 0.5), border=None):
        tw, th = int(w * S), int(h * S)
        if mode == "cover":
            r = max(tw / im.width, th / im.height)
            nw, nh = int(im.width * r + 0.5), int(im.height * r + 0.5)
            rs = im.resize((nw, nh), Image.LANCZOS)
            ox = int((nw - tw) * focus[0])
            oy = int((nh - th) * focus[1])
            out = rs.crop((ox, oy, ox + tw, oy + th))
            self.im.paste(out, (int(x * S), int(y * S)))
        else:
            r = min(tw / im.width, th / im.height)
            nw, nh = int(im.width * r), int(im.height * r)
            rs = im.resize((nw, nh), Image.LANCZOS)
            px, py = int(x * S + (tw - nw) / 2), int(y * S + (th - nh) / 2)
            if rs.mode == "RGBA":
                self.im.paste(rs, (px, py), rs)
            else:
                self.im.paste(rs, (px, py))
            x, y, w, h = px / S, py / S, nw / S, nh / S
        if border:
            self.rect(x, y, w, h, outline=border, width=1)
        return (x, y, w, h)

    # --- каркас слайда ---
    def header(self, tag, title, sub=None):
        self.text(56, 34, tag, 12, "mono", "acc")
        self.text(56, 54, title, 32, "bold", "fg")
        if sub:
            self.text(56, 96, sub, 15, "sans", "mute", w=1100)

    def footer(self, n, total=None):
        self.text(56, 694, "ВИД С БОРТА · инсталляция для ИТ-этажа МАИ", 11, "mono", "mute")
        self.text(1224, 694, f"{n:02d}", 11, "mono", "mute", anchor="r")

    def save(self, path, q=86):
        self.im.save(path, "JPEG", quality=q, subsampling=0)


def callout(p, x, y, n, tx=None, ty=None, r=11):
    p.ellipse(x, y, r, fill="acc", outline=(255, 255, 255), width=1.5)
    p.text(x, y - 8, str(n), 13, "bold", (255, 255, 255), anchor="c")


# ---------- «карандашные» примитивы для эскизов -------------
INK = (52, 52, 56)
RED = (190, 32, 36)
PENCIL = (96, 96, 100)


def jl(p, a, b, col=INK, w=1.6, j=1.6, passes=2, rnd=None):
    rnd = rnd or random
    for k in range(passes):
        a2 = (a[0] + rnd.uniform(-j, j), a[1] + rnd.uniform(-j, j))
        b2 = (b[0] + rnd.uniform(-j, j), b[1] + rnd.uniform(-j, j))
        # лёгкий изгиб
        mx = (a2[0] + b2[0]) / 2 + rnd.uniform(-j, j)
        my = (a2[1] + b2[1]) / 2 + rnd.uniform(-j, j)
        pts = [a2, (mx, my), b2]
        p.line(pts, col, w * (1.0 if k == 0 else 0.6))


def jpoly(p, pts, col=INK, w=1.6, close=True, rnd=None):
    n = len(pts)
    for i in range(n if close else n - 1):
        jl(p, pts[i], pts[(i + 1) % n], col, w, rnd=rnd)


def jrect(p, x, y, w, h, col=INK, lw=1.6, rnd=None):
    jpoly(p, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, lw, rnd=rnd)


def jellipse(p, cx, cy, rx, ry=None, col=INK, w=1.6, rnd=None, steps=28):
    rnd = rnd or random
    ry = rx if ry is None else ry
    for k in range(2):
        pts = []
        off = rnd.uniform(0, 6.28)
        for i in range(steps + 3):
            a = off + i * 2 * math.pi / steps
            jx, jy = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
            pts.append((cx + rx * math.cos(a) * (1 + 0.01 * jx) + jx * 0.8, cy + ry * math.sin(a) * (1 + 0.01 * jy) + jy * 0.8))
        p.line(pts, col, w * (1 if k == 0 else 0.6))


def hatch(p, poly, col=PENCIL, gap=6, ang=45, w=0.7):
    xs = [q[0] for q in poly]; ys = [q[1] for q in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon([(x * S, y * S) for x, y in poly], fill=255)
    layer = Image.new("RGB", (W, H), p.c(p.t["bg"]))
    ld = ImageDraw.Draw(layer)
    t = math.tan(math.radians(ang))
    c = x0 - (y1 - y0) / t if t else x0
    x = x0 - (y1 - y0) / max(t, 0.01)
    while x < x1 + 5:
        ld.line([(x * S, y1 * S), ((x + (y1 - y0) / max(t, 0.01)) * S, y0 * S)], fill=col, width=max(1, int(w * S)))
        x += gap
    box = (int(x0 * S) - 2, int(y0 * S) - 2, int(x1 * S) + 2, int(y1 * S) + 2)
    p.im.paste(layer.crop(box), box[:2], mask.crop(box))


def person(p, x, y, h, col=INK, w=1.6, facing=1, rnd=None):
    """Человечек в стиле наброска. x,y — ступни, h — высота в логических px."""
    hd = h * 0.13
    jellipse(p, x, y - h + hd, hd, col=col, w=w, rnd=rnd)
    jl(p, (x, y - h + hd * 2), (x, y - h * 0.48), col, w, rnd=rnd)
    jl(p, (x, y - h * 0.48), (x - h * 0.1, y), col, w, rnd=rnd)
    jl(p, (x, y - h * 0.48), (x + h * 0.1, y), col, w, rnd=rnd)
    jl(p, (x, y - h * 0.78), (x - h * 0.16, y - h * 0.5), col, w, rnd=rnd)
    jl(p, (x, y - h * 0.78), (x + h * 0.16 * facing, y - h * 0.58), col, w, rnd=rnd)


def person_solid(p, x, y, h, fill=(60, 60, 64)):
    hd = h * 0.075
    p.ellipse(x, y - h + hd, hd, fill=fill)
    p.rect(x - h * 0.11, y - h + hd * 2.1, h * 0.22, h * 0.40, fill=fill, r=h * 0.05)
    p.rect(x - h * 0.09, y - h * 0.50, h * 0.075, h * 0.50, fill=fill)
    p.rect(x + h * 0.015, y - h * 0.50, h * 0.075, h * 0.50, fill=fill)


def arrow(p, a, b, col="fg", w=1.4, head=7):
    p.line([a, b], col, w)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for s in (-0.45, 0.45):
        p.line([b, (b[0] - head * math.cos(ang + s), b[1] - head * math.sin(ang + s))], col, w)


def dim_h(p, x0, x1, y, label, col="fg", size=12, tick=5, off=-14):
    p.line([(x0, y), (x1, y)], col, 1)
    for x in (x0, x1):
        p.line([(x, y - tick), (x, y + tick)], col, 1)
        p.line([(x - 3, y + 3), (x + 3, y - 3)], col, 1.4)
    p.text((x0 + x1) / 2, y + off, label, size, "mono", col, anchor="c")


def dim_v(p, x, y0, y1, label, col="fg", size=12, tick=5, off=8):
    p.line([(x, y0), (x, y1)], col, 1)
    for y in (y0, y1):
        p.line([(x - tick, y), (x + tick, y)], col, 1)
        p.line([(x - 3, y + 3), (x + 3, y - 3)], col, 1.4)
    p.text(x + off, (y0 + y1) / 2 - size * 0.6, label, size, "mono", col)
