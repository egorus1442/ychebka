"""Готовит пример для ЛР3: картинку, выборки классов (по цветовым кластерам)
и раскрашивает результат по номерам классов из альфа-канала."""
import struct
import sys

import numpy as np
from PIL import Image

PALETTE = [(230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200),
           (245, 130, 48), (145, 30, 180), (70, 240, 240), (240, 50, 230)]

if sys.argv[1] == "prepare":
    from skimage import data
    from sklearn.cluster import KMeans
    img = data.chelsea()  # кошка, 451x300
    Image.fromarray(img).save("in3.png")
    h, w, _ = img.shape
    with open("in3.data", "wb") as f:
        f.write(struct.pack("<ii", w, h))
        f.write(Image.fromarray(img).convert("RGBA").tobytes())
    nc = 5
    labels = KMeans(nc, n_init=4, random_state=0).fit_predict(img.reshape(-1, 3).astype(float))
    rng = np.random.default_rng(0)
    lines = ["in3.data", "out3.data", str(nc)]
    for j in range(nc):
        idx = rng.choice(np.flatnonzero(labels == j), 50, replace=False)
        lines.append("50 " + " ".join(f"{i % w} {i // w}" for i in idx))
    open("in3.txt", "w").write("\n".join(lines) + "\n")
else:
    with open("out3.data", "rb") as f:
        w, h = struct.unpack("<ii", f.read(8))
        px = np.frombuffer(f.read(w * h * 4), np.uint8).reshape(h, w, 4)
    Image.fromarray(np.array(PALETTE, np.uint8)[px[:, :, 3] % 8]).save("out3.png")
