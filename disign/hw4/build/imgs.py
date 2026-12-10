import viz, assets
from PIL import Image
import os
os.makedirs("gen", exist_ok=True)
viz.compose1().save("gen/v1.png")
viz.compose3().save("gen/v3.png")
viz.closeup().save("gen/close.png")
viz.angled().save("gen/angled.png")
for i in range(5):
    viz.porthole_img(i).save(f"gen/ph{i}.png")
    viz.era_img(i).save(f"gen/era{i}.png")
    viz.under_img(i).save(f"gen/under{i}.png")
for name, amb, br in (("day", 1.0, 1.0), ("eve", 0.62, 1.25), ("night", 0.2, 1.55), ("idle", 0.7, 0.38)):
    viz.compose1(brightness=br, ambient=amb).save(f"gen/st_{name}.png")
print("done")
