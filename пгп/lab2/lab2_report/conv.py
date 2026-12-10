"""Конвертер PNG/JPG <-> формат ЛР2 (w, h, затем пиксели RGBA).

python3 conv.py to_data in.png in.data
python3 conv.py to_png out.data out.png
"""
import struct
import sys

from PIL import Image


def to_data(src, dst):
    img = Image.open(src).convert("RGBA")
    w, h = img.size
    with open(dst, "wb") as f:
        f.write(struct.pack("<ii", w, h))
        f.write(img.tobytes())


def to_png(src, dst):
    with open(src, "rb") as f:
        w, h = struct.unpack("<ii", f.read(8))
        data = f.read(w * h * 4)
    Image.frombytes("RGBA", (w, h), data).convert("RGB").save(dst)


if __name__ == "__main__":
    {"to_data": to_data, "to_png": to_png}[sys.argv[1]](sys.argv[2], sys.argv[3])
