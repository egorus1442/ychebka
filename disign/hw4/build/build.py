import sys, os, importlib
import fitz
import slides_a
mods = [slides_a]
try:
    import slides_b
    mods.append(slides_b)
except ImportError:
    pass

order = [f"s{i:02d}" for i in range(1, 25)]
only = [int(a) for a in sys.argv[1:]]
os.makedirs("out", exist_ok=True)
pages = []
for name in order:
    n = int(name[1:])
    if only and n not in only:
        continue
    fn = None
    for m in mods:
        fn = getattr(m, name, fn)
    if fn is None:
        continue
    pg = fn()
    path = f"out/{name}.jpg"
    pg.save(path, 86)
    pages.append(path)
    print("ok", name, os.path.getsize(path) // 1024, "KB")

if not only:
    doc = fitz.open()
    for path in pages:
        img = fitz.open(path)
        rect = img[0].rect
        pdfbytes = img.convert_to_pdf()
        imgpdf = fitz.open("pdf", pdfbytes)
        page = doc.new_page(width=1280, height=720)
        page.show_pdf_page(page.rect, imgpdf, 0)
    doc.save("../presentation.pdf", deflate=True, garbage=3)
    print("PDF", os.path.getsize("../presentation.pdf") // 1024, "KB", len(pages), "pages")
