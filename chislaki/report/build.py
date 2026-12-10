import os
import re
import subprocess
import zipfile

import fitz  # pymupdf — только чтобы найти номера страниц для содержания
import pypandoc

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, "отчет.md")
REF = "/tmp/report_reference.docx"
OUT = os.path.join(ROOT, "Отчет_ЧМ_Кармишен.docx")
TEXT_WIDTH = 9355  # ширина текста в twips (A4, поля 3 см / 1,5 см)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def para(text="", align="center", bold=False, size=28, ind=0, tab=False, page=""):
    ppr = f'<w:jc w:val="{align}"/><w:ind w:left="{ind}" w:firstLine="0"/><w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/>'
    if tab:
        ppr = f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{TEXT_WIDTH}"/></w:tabs>' + ppr
    rpr = f'<w:rPr>{"<w:b/>" if bold else ""}<w:sz w:val="{size}"/></w:rPr>'
    runs = f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'
    if tab:
        runs += f'<w:r>{rpr}<w:tab/></w:r><w:r>{rpr}<w:t>{page}</w:t></w:r>'
    return f'<w:p><w:pPr>{ppr}</w:pPr>{runs}</w:p>'


def raw(xml):
    return f"\n```{{=openxml}}\n{xml}\n```\n"


PAGEBREAK = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'

TITLE = "".join([
    para("Московский Авиационный Институт"),
    para("(национальный исследовательский университет)"),
    para(),
    para("Факультет Прикладной математики и физики"),
    para(),
    para("Кафедра Вычислительной математики и программирования"),
    *[para()] * 5,
    para("Отчет по лабораторным работам 5, 6 и 7", bold=True),
    para("по дисциплине"),
    para("«Численные методы»", bold=True),
    para("IV курс, VII семестр"),
    *[para()] * 4,
    para("Студент: Кармишен Е. С.", align="left"),
    para("Группа: М8О-415Б-23", align="left"),
    para("Вариант: 1 (ЛР5), 10 (ЛР6), 1 (ЛР7)", align="left"),
    para("Преподаватель: Ревизников Д. Л.", align="left"),
    *[para()] * 4,
    para("Москва 2026"),
    PAGEBREAK,
])


def headings(md):
    return [(len(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^(#{1,2}) (.+)$", md, re.M)]


def toc(md, pages):
    items = [para("Содержание", align="left", bold=True), para()]
    for (level, text), page in zip(headings(md), pages):
        items.append(para(text, align="left", ind=300 if level == 1 else 600, tab=True, page=page))
    return "".join(items)


def prepare(md, pages):
    md = md.replace("{{TITLE}}", raw(TITLE)).replace("{{TOC}}", raw(toc(md, pages)))
    md = md.replace("{{PAGEBREAK}}", raw(PAGEBREAK))
    fig = tab = 0

    def figure(m):
        nonlocal fig
        fig += 1
        path = os.path.join(ROOT, m.group(1).strip())
        return f"![]({path}){{width=15.5cm}}\n" + raw(para(f"Рис. {fig}. {m.group(2).strip()}", size=28))

    def table(m):
        nonlocal tab
        tab += 1
        return raw(para(f"Таблица {tab}. {m.group(1).strip()}", align="left", size=24).replace("<w:pPr>", "<w:pPr><w:keepNext/>"))

    md = re.sub(r"\{\{FIG (.+?) \| (.+?)\}\}", figure, md)
    return re.sub(r"\{\{TAB (.+?)\}\}", table, md)


TBL_PR = ('<w:tblPr><w:tblStyle w:val="Table"/><w:tblW w:w="5000" w:type="pct"/><w:jc w:val="center"/>'
          '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr>')
CELL_P = '<w:pStyle w:val="Compact" /><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/>'


def format_table(tbl):
    tbl = re.sub(r"<w:tblPr>.*?</w:tblPr>", TBL_PR, tbl, flags=re.S)
    tbl = tbl.replace('<w:pStyle w:val="Compact" />', CELL_P)
    head, rest = tbl.split("</w:tr>", 1)
    return run_props(head, "<w:b/>") + "</w:tr>" + run_props(rest, "")


def run_props(xml, extra):
    props = extra + '<w:sz w:val="22"/>'
    return re.sub(r"<w:r>(<w:rPr>)?", lambda m: f"<w:r><w:rPr>{props}" + ("" if m.group(1) else "</w:rPr>"), xml)


def postprocess(path):
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    doc = files["word/document.xml"].decode()
    doc = re.sub(r"<w:tbl>.*?</w:tbl>", lambda t: format_table(t.group(0)) + "<w:p/>", doc, flags=re.S)
    doc = re.sub(r"<w:p>(<w:pPr>(?:(?!</w:pPr>).)*</w:pPr>)?((?:(?!</w:p>).)*<w:drawing>)",
                 lambda m: '<w:p><w:pPr><w:jc w:val="center"/><w:ind w:firstLine="0"/></w:pPr>' + m.group(2), doc, flags=re.S)
    files["word/document.xml"] = doc.encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)


FONT = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Times New Roman"/>'
FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
          '<w:p><w:pPr><w:jc w:val="center"/><w:ind w:firstLine="0"/></w:pPr>'
          '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
          '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
          '</w:p></w:ftr>')
SECT = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter1"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="850" w:bottom="1134" w:left="1701" w:header="720" w:footer="720" w:gutter="0"/>'
        '<w:titlePg/></w:sectPr>')


def set_style(styles, sid, ppr=None, rpr=None):
    def fix(m):
        s = re.sub(r"<w:pPr>.*?</w:pPr>|<w:rPr>.*?</w:rPr>", "", m.group(0), flags=re.S)
        add = (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + (f"<w:rPr>{rpr}</w:rPr>" if rpr else "")
        return s.replace("</w:style>", add + "</w:style>")
    return re.sub(rf'<w:style [^>]*w:styleId="{sid}".*?</w:style>', fix, styles, count=1, flags=re.S)


def make_reference():
    base = "/tmp/pandoc_base.docx"
    subprocess.run([pypandoc.get_pandoc_path(), "-o", base, "--print-default-data-file", "reference.docx"], check=True)
    with zipfile.ZipFile(base) as z:
        files = {n: z.read(n) for n in z.namelist()}
    st = files["word/styles.xml"].decode()
    st = re.sub(r"<w:rPrDefault>.*?</w:rPrDefault>",
                f'<w:rPrDefault><w:rPr>{FONT}<w:sz w:val="28"/><w:szCs w:val="28"/><w:lang w:val="ru-RU"/></w:rPr></w:rPrDefault>', st, flags=re.S)
    st = re.sub(r"<w:pPrDefault>.*?</w:pPrDefault>", '<w:pPrDefault><w:pPr><w:spacing w:after="0"/></w:pPr></w:pPrDefault>', st, flags=re.S)
    st = set_style(st, "BodyText", '<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/><w:ind w:firstLine="709"/><w:jc w:val="both"/>')
    st = set_style(st, "Compact", '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/>')
    for sid, lvl in (("Heading1", 0), ("Heading2", 1)):
        st = set_style(st, sid, f'<w:keepNext/><w:spacing w:before="240" w:after="120" w:line="360" w:lineRule="auto"/><w:ind w:firstLine="0"/><w:outlineLvl w:val="{lvl}"/>',
                       f'{FONT}<w:b/><w:color w:val="000000"/><w:sz w:val="28"/><w:szCs w:val="28"/>')
    borders = "".join(f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="000000"/>' for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    st = re.sub(r'(<w:style [^>]*w:styleId="Table".*?<w:tblPr>)', rf"\1<w:tblBorders>{borders}</w:tblBorders>", st, count=1, flags=re.S)
    files["word/styles.xml"] = st.encode()
    doc = files["word/document.xml"].decode()
    files["word/document.xml"] = re.sub(r"<w:sectPr>.*?</w:sectPr>", SECT, doc, flags=re.S).encode()
    files["word/footer1.xml"] = FOOTER.encode()
    rels = files["word/_rels/document.xml.rels"].decode()
    files["word/_rels/document.xml.rels"] = rels.replace("</Relationships>",
        '<Relationship Id="rIdFooter1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/></Relationships>').encode()
    ct = files["[Content_Types].xml"].decode()
    files["[Content_Types].xml"] = ct.replace("</Types>",
        '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>').encode()
    with zipfile.ZipFile(REF, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)


def build(pages):
    md = open(SRC, encoding="utf-8").read()
    pypandoc.convert_text(prepare(md, pages), "docx", format="markdown", outputfile=OUT,
                          extra_args=[f"--reference-doc={REF}"])
    postprocess(OUT)
    return md


def find_pages(md):
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", OUT, "--outdir", "/tmp"],
                   check=True, capture_output=True)
    pdf = fitz.open(os.path.join("/tmp", os.path.basename(OUT).replace(".docx", ".pdf")))
    lines = [[s.strip() for s in page.get_text().splitlines()] for page in pdf]
    pages, start = [], 2
    for _, text in headings(md):
        start = next(i for i in range(start, len(lines)) if text in lines[i])
        pages.append(str(start + 1))
    return pages


if __name__ == "__main__":
    make_reference()
    md = build(["0"] * 30)
    build(find_pages(md))
    print("готово:", OUT)
