import csv
import os
import shutil
import subprocess

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "submission")
FONT_DIR = "/System/Library/Fonts/Supplemental"
pdfmetrics.registerFont(TTFont("Arial", os.path.join(FONT_DIR, "Arial.ttf")))
pdfmetrics.registerFont(TTFont("Arial-Bold", os.path.join(FONT_DIR, "Arial Bold.ttf")))

H = ParagraphStyle("h", fontName="Arial-Bold", fontSize=14, spaceAfter=8)
H2 = ParagraphStyle("h2", fontName="Arial-Bold", fontSize=11, spaceBefore=8, spaceAfter=4)
P = ParagraphStyle("p", fontName="Arial", fontSize=9, leading=12)
C = ParagraphStyle("c", fontName="Arial", fontSize=8, leading=10)

NAMES = {
    "chars_no_spaces": "Знаков без пробелов",
    "chars_with_spaces": "Знаков с пробелами",
    "N": "Объём текста N",
    "V": "Размер словаря V",
    "TTR": "TTR (весь текст)",
    "TTR_first200": "TTR, первые 200 слов",
    "MATTR_100": "MATTR (окно 100)",
    "sentences": "Предложений m",
    "mean_sentence": "Средняя длина предложения",
    "sd_sentence": "Ст. отклонение длины",
    "CV_sentence": "Коэф. вариации длины",
    "min_sentence": "Мин. длина предложения",
    "max_sentence": "Макс. длина предложения",
    "paragraphs": "Абзацев",
    "Heaps_K": "Хипс: K",
    "Heaps_beta": "Хипс: β",
}


def nice(key):
    if key in NAMES:
        return NAMES[key]
    if key.startswith("count_"):
        return f"«{key[6:]}», количество" if key[6:] not in PUNCT_RU else f"{PUNCT_RU[key[6:]]}, количество"
    if key.endswith("_per_1000"):
        k = key[:-9]
        return f"«{k}» на 1000 слов" if k not in PUNCT_RU else f"{PUNCT_RU[k]} на 1000 слов"
    return key


PUNCT_RU = {"dash": "Тире", "hyphen": "Дефис", "comma": "Запятая", "colon": "Двоеточие",
            "semicolon": "Точка с запятой", "ellipsis": "Многоточие", "question": "Вопр. знак",
            "exclam": "Воскл. знак", "parenthesis": "Скобки", "quotes": "Кавычки"}


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def table(data, widths, header_bg="#1f618d"):
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Arial"),
        ("FONTNAME", (0, 0), (-1, 0), "Arial-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f4")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
    ]))
    return t


def comp_rows(path):
    rows = read(path)
    cols = list(rows[0].keys())
    data = [cols]
    for r in rows:
        data.append([nice(r[cols[0]])] + [r[c] for c in cols[1:]])
    return data


def summary_pdf():
    doc = SimpleDocTemplate(os.path.join(OUT, "summary_table.pdf"), pagesize=A4,
                            leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    story = [Paragraph("Сводная таблица показателей", H),
             Paragraph("Все значения рассчитаны скриптом analyze.py. Частоты слов и знаков даны в двух видах: "
                       "абсолютное количество и количество на 1000 слов текста. Выбранные для основного сравнения "
                       "показатели (зафиксированы до редактирования): «что», «как», тире.", P),
             Paragraph("Повторный запуск: четыре текста", H2)]
    data = comp_rows(os.path.join(ROOT, "results", "comparison.csv"))
    story.append(table(data, [5.6 * cm] + [3 * cm] * 4))
    story += [PageBreak(), Paragraph("Первый запуск: три текста (до редактирования)", H2)]
    data = comp_rows(os.path.join(ROOT, "results_run1", "comparison.csv"))
    story.append(table(data, [5.6 * cm] + [3.5 * cm] * 3, "#7f8c8d"))
    doc.build(story)


def formulas_pdf():
    rows = {r["text"]: r for r in read(os.path.join(ROOT, "results", "summary.csv"))}
    order = ["my_1", "my_2", "ai_draft", "ai_final"]
    spec = [
        ("Объём текста N", "N = число всех словоупотреблений (с повторами)", "N"),
        ("Размер словаря V", "V = число различных словоформ", "V"),
        ("TTR", "TTR = V / N", "TTR"),
        ("TTR (первые 200 слов)", "TTR(200) = V(200) / 200", "TTR_first200"),
        ("MATTR", "MATTR = (1/(N−99)) · Σ V(i)/100, окна 1–100, 2–101, …", "MATTR_100"),
        ("Число предложений m", "по правилам разбиения (см. analyze.py)", "sentences"),
        ("Средняя длина предложения", "L(ср) = N / m", "mean_sentence"),
        ("Ст. отклонение длины", "σ = √( Σ (L(i) − L(ср))² / m )", "sd_sentence"),
        ("Коэффициент вариации", "CV = σ / L(ср)", "CV_sentence"),
        ("Частота «что»", "f = n(что) / N · 1000", "что_per_1000"),
        ("Частота «как»", "f = n(как) / N · 1000", "как_per_1000"),
        ("Частота тире", "f = n(—, –) / N · 1000", "dash_per_1000"),
        ("Частота двоеточия", "f = n(:) / N · 1000", "colon_per_1000"),
        ("Частота «в»", "f = n(в) / N · 1000", "в_per_1000"),
        ("Закон Хипса: K", "V(n) = K · n^β, МНК по log V = log K + β log n", "Heaps_K"),
        ("Закон Хипса: β", "то же", "Heaps_beta"),
        ("Знаков без пробелов", "все символы, кроме пробельных", "chars_no_spaces"),
    ]
    head = ["Показатель", "Формула", "Мой текст 1", "Мой текст 2", "ИИ-эссе", "Новое эссе"]
    data = [head] + [[Paragraph(a, C), Paragraph(b, C)] + [rows[t][k] for t in order] for a, b, k in spec]

    doc = SimpleDocTemplate(os.path.join(OUT, "formulas_and_results.pdf"), pagesize=landscape(A4),
                            leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.2 * cm, bottomMargin=1.2 * cm)
    story = [Paragraph("Таблица формул и значений, полученных при подсчёте", H),
             Paragraph("Правила подсчёта: регистр не учитывается; «ё» = «е»; знаки препинания не являются словами; "
                       "предлоги, союзы и местоимения учитываются; разные словоформы считаются отдельно; слово с "
                       "внутренним дефисом — одно слово; тире (—, –, дефис между пробелами) и дефис внутри слова "
                       "различаются. Конец предложения — «.», «!», «?», «…» перед заглавной буквой/цифрой/кавычкой "
                       "или в конце абзаца; точки в сокращениях и после инициалов («М.В. Глушко») и многоточие "
                       "перед строчной буквой концом предложения не считаются.", P),
             Spacer(1, 6),
             table(data, [4.3 * cm, 8.3 * cm] + [3.3 * cm] * 4),
             Spacer(1, 8),
             Paragraph("Закон Ципфа: f · r = c, где f — частота слова, r — его ранг в частотном списке. "
                       "Закон Хипса: V(n) = K · n^β. Графики построены на одинаковых начальных фрагментах — "
                       "первые 305 слов каждого текста (длина самого короткого текста, my_1).", P),
             PageBreak(),
             Paragraph("Графики", H),
             Image(os.path.join(ROOT, "results", "graphs.png"), width=26 * cm, height=26 * cm * 0.37)]
    doc.build(story)


def h(text):
    return text.replace("&", "&amp;").replace("<", "&lt;")


def report_docx():
    import sys
    sys.path.insert(0, os.path.join(ROOT, "_build"))
    import report_docx as rd
    rows = {r["text"]: r for r in read(os.path.join(ROOT, "results", "summary.csv"))}
    rd.build(os.path.join(OUT, "report_changes.docx"), rows)


def copy_files():
    pairs = [
        ("texts/my_1.txt", "1_source_texts/my_1.txt"),
        ("texts/my_2.txt", "1_source_texts/my_2.txt"),
        ("texts/ai_draft.txt", "2_ai_essay/ai_draft.txt"),
        ("texts/ai_final.txt", "6_final_essay/ai_final.txt"),
        ("hypotheses.txt", "3_analysis/hypotheses.txt"),
        ("analysis_ai.txt", "3_analysis/analysis_ai.txt"),
        ("analyze.py", "4_script/analyze.py"),
        ("analyze.py", "4_script/analyze.txt"),
        ("README_run.txt", "4_script/README_run.txt"),
        ("results/graphs.png", "5_graphs/graphs.png"),
    ]
    for src, dst in pairs:
        d = os.path.join(OUT, dst)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy(os.path.join(ROOT, src), d)
    for src, dst in (("results_run1", "results_run1"), ("results", "results_run2")):
        shutil.copytree(os.path.join(ROOT, src), os.path.join(OUT, "4_script", dst), dirs_exist_ok=True)


if __name__ == "__main__":
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    summary_pdf()
    formulas_pdf()
    report_docx()
    copy_files()
    for name in ("summary_table.pdf", "formulas_and_results.pdf", "report_changes.docx"):
        shutil.move(os.path.join(OUT, name), os.path.join(OUT, "3_analysis", name))
    zip_path = os.path.join(ROOT, "hw3_submission")
    shutil.make_archive(zip_path, "zip", OUT)
    print("OK:", zip_path + ".zip")
