"""Собирает отчёты ЛР1 и ЛР2 по шаблону.

Замеры и скриншоты берутся из reports/results/ (распакованный results.zip из Colab):
bench1.txt, bench2.txt, sys.txt, in.png, out.png. Если их нет — вставляется пометка.
"""
import copy
import os
import subprocess

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, "Шаблон отчета ЛР.docx")
RES = os.environ.get("RES", os.path.join(ROOT, "reports", "results"))

FIO = "Кармишен Егор Сергеевич"
GROUP = "М8О-415Б-23"
YEAR = "2026"
COURSE = "Программирование графических процессоров"
TODO = "[Будет заполнено после запуска замеров на GPU]"


def read(name):
    path = os.path.join(RES, name)
    return open(path, encoding="utf-8").read() if os.path.exists(path) else None


def parse_bench(text):
    """-> (свойства GPU: dict, заголовок размеров: list, строки: [(конфиг, [числа])])"""
    props, sizes, rows = {}, [], []
    if not text:
        return props, sizes, rows
    table = False
    for line in text.splitlines():
        if not table and ":" in line:
            k, v = line.split(":", 1)
            props[k.strip()] = v.strip()
        if line.startswith("config"):
            sizes = line.split()[1:]
            table = True
        elif table and line.strip():
            parts = line.split()
            rows.append((parts[0], parts[1:]))
    return props, sizes, rows


def hw_text(props, sys_text, task_note):
    if not props:
        return [TODO]
    gb = int(props["Global memory"]) / 2**30
    lines = [
        f"Замеры выполнялись в Google Colab на графическом процессоре {props['GPU']}:",
        f"compute capability — {props['Compute capability']}; "
        f"графическая память — {int(props['Global memory'])} байт ({gb:.1f} ГБ); "
        f"разделяемая память на блок — {props['Shared memory per block']} байт; "
        f"константная память — {props['Constant memory']} байт; "
        f"регистров на блок — {props['Registers per block']}; "
        f"максимум нитей в блоке — {props['Max threads per block']}; "
        f"максимальный размер сетки блоков — {props['Max grid']}; "
        f"количество мультипроцессоров — {props['Multiprocessors']}.",
    ]
    if sys_text:
        lines.append("Процессор, оперативная память, диск и программное обеспечение "
                     "машины, на которой проводились замеры:")
        lines += [l.strip() for l in sys_text.splitlines() if l.strip()]
    lines.append("Разработка велась в IDE Cursor на macOS. " + task_note)
    return lines


def speedup_text(sizes, rows):
    if not rows:
        return None
    cpu = [r for r in rows if r[0] == "CPU"]
    gpu = [r for r in rows if r[0] != "CPU"]
    if not cpu:
        return None
    cpu_t = float(cpu[0][1][-1])
    best = min(gpu, key=lambda r: float(r[1][-1]))
    worst = max(gpu, key=lambda r: float(r[1][-1]))
    best_t, worst_t = float(best[1][-1]), float(worst[1][-1])
    ratio = cpu_t / best_t
    cmp = (f"ускорение примерно в {ratio:.0f} раз" if ratio >= 1.5 else
           f"соизмеримо с CPU" if ratio > 0.67 else f"GPU медленнее в {1 / ratio:.1f} раза")
    return (f"На наибольшем тесте ({sizes[-1]}) CPU работает {cpu_t:.2f} мс, "
            f"лучшая конфигурация GPU {best[0]} — {best_t:.4f} мс "
            f"({cmp}), худшая {worst[0]} — {worst_t:.4f} мс. ")


# ---------- работа с docx ----------

def set_runs(p, texts):
    for r in p.runs:
        r.font.highlight_color = None
    for r, t in zip(p.runs, texts):
        if t is not None:
            r.text = t


def insert_after(anchor, text="", bold=False, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                 mono=False, indent=True):
    new = copy.deepcopy(anchor._p)
    for child in list(new):
        if child.tag.endswith("}r"):
            new.remove(child)
    for pb in new.findall(".//" + qn("w:pageBreakBefore")):
        pb.getparent().remove(pb)
    anchor._p.addnext(new)
    p = docx.text.paragraph.Paragraph(new, anchor._parent)
    p.alignment = align
    if indent and not mono and text:
        p.paragraph_format.first_line_indent = Cm(1.25)
    if text:
        r = p.add_run(text)
        r.bold = bold
        r.font.size = Pt(10 if mono else size)
        r.font.name = "Courier New" if mono else "Times New Roman"
    return p


def insert_table_after(anchor, header, rows):
    t = DOC.add_table(rows=1 + len(rows), cols=len(header))
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "4")
        b.set(qn("w:color"), "000000")
        borders.append(b)
    t._tbl.tblPr.append(borders)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate([header] + rows):
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ""
            r = cell.paragraphs[0].add_run(str(val))
            r.font.size = Pt(9)
            r.font.name = "Times New Roman"
            r.bold = i == 0
    anchor._p.addnext(t._tbl)
    return t


def insert_picture_after(anchor, path, width_cm=7.5):
    p = insert_after(anchor, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
    p.add_run().add_picture(path, width=Cm(width_cm))
    return p


def build(lab, topic, sections, out_docx, course=COURSE):
    global DOC
    d = DOC = docx.Document(TEMPLATE)
    ps = d.paragraphs
    set_runs(ps[9], [None, str(lab)])
    set_runs(ps[10], [None, course])
    set_runs(ps[14], [topic])
    set_runs(ps[25], [None, "", FIO])
    set_runs(ps[26], [None, "", GROUP])
    set_runs(ps[36], [None, YEAR])
    for p in ps[:37]:
        set_runs(p, [])
    for p in (ps[23], ps[24], ps[34], ps[35]):
        p._p.getparent().remove(p._p)
    ps[37].paragraph_format.page_break_before = True

    headings = {}
    for p in ps[37:]:
        txt = p.text.strip()
        if p.runs and p.runs[0].bold and txt in sections:
            headings[txt] = p
        else:
            p._p.getparent().remove(p._p)

    for name, items in sections.items():
        anchor = headings[name]
        for item in items:
            kind = item[0]
            if kind == "p":
                anchor = insert_after(anchor, item[1])
            elif kind == "code":
                for line in item[1].splitlines():
                    anchor = insert_after(anchor, line, mono=True,
                                          align=WD_ALIGN_PARAGRAPH.LEFT)
            elif kind == "table":
                tbl = insert_table_after(anchor, item[1], item[2])
                anchor = insert_after(anchor)
                tbl._tbl.addnext(anchor._p)
            elif kind == "img":
                anchor = insert_picture_after(anchor, item[1], item[2] if len(item) > 2 else 7.5)
                anchor = insert_after(anchor, item[3] if len(item) > 3 else "",
                                      align=WD_ALIGN_PARAGRAPH.CENTER, indent=False)
        insert_after(anchor)  # пустая строка перед следующим разделом
    d.save(out_docx)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir",
                    os.path.dirname(out_docx), out_docx], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("saved", out_docx)


def results_items(bench_name, size_label, cpu_note):
    props, sizes, rows = parse_bench(read(bench_name))
    if not rows:
        return props, sizes, rows, [("p", TODO)]
    header = ["Конфигурация"] + [f"{size_label}{s}" for s in sizes]
    items = [
        ("p", "Время работы ядра в миллисекундах (мс), среднее по нескольким запускам; "
              "время копирования данных между CPU и GPU не учитывается. "
              "Последняя строка — последовательная реализация на CPU. " + cpu_note),
        ("table", header, [[r[0]] + r[1] for r in rows]),
    ]
    return props, sizes, rows, items


# ---------- ЛР1 ----------

def lab1():
    props, sizes, rows, res_items = results_items(
        "bench1.txt", "n = ",
        "Конфигурация <<<a, b>>> — a блоков по b нитей.")
    sp = speedup_text(sizes, rows) or ""
    sections = {
        "Условие": [
            ("p", "Цель работы — ознакомление и установка программного обеспечения для работы "
                  "с программно-аппаратной архитектурой параллельных вычислений CUDA, "
                  "реализация одной из примитивных операций над векторами. "
                  "Вещественный тип — double, результаты выводятся с относительной точностью "
                  "10⁻¹⁰, размер вектора n < 2²⁵."),
            ("p", "Вариант 7. Поэлементное вычисление модуля вектора. На первой строке задано "
                  "число n — размер вектора, на следующей — n вещественных чисел. "
                  "Необходимо вывести n чисел — модули элементов исходного вектора."),
        ],
        "Программное и аппаратное обеспечение": [("p", t) for t in hw_text(
            props, read("sys.txt"),
            "Проверяющая система: nvcc 12.0, Ubuntu 24.04.1 LTS, NVIDIA GeForce GTX 1650 "
            "(compute capability 7.5, как и у GPU для замеров).")],
        "Метод решения": [
            ("p", "Вычисление модуля каждого элемента не зависит от остальных, поэтому задача "
                  "идеально распараллеливается: каждая нить GPU обрабатывает свои элементы. "
                  "Вектор считывается в оперативную память (host), копируется в глобальную "
                  "память видеокарты (cudaMemcpy), на GPU запускается ядро, после чего "
                  "результат копируется обратно и выводится."),
            ("p", "Число нитей фиксировано (256 блоков по 256 нитей) и не зависит от n. "
                  "Нить с глобальным номером idx = blockIdx.x * blockDim.x + threadIdx.x "
                  "обрабатывает элементы idx, idx + offset, idx + 2·offset, …, где "
                  "offset = blockDim.x * gridDim.x — общее число нитей. Так обрабатывается "
                  "вектор любой длины, а соседние нити обращаются к соседним ячейкам памяти "
                  "(объединённый доступ к глобальной памяти)."),
            ("p", "Источники: лекции курса «Введение в CUDA», «Программные возможности CUDA», "
                  "«Память CUDA»; CUDA C++ Programming Guide (docs.nvidia.com/cuda)."),
        ],
        "Описание программы": [
            ("p", "Программа состоит из одного файла lab1.cu."),
            ("p", "Макрос CSC(call) проверяет код возврата функций CUDA API (тип cudaError_t); "
                  "при ошибке выводит в stderr строку «ERROR: …», освобождает память и "
                  "завершает программу с кодом 0."),
            ("p", "Ядро abs_kernel(double *arr, int n) — вычисляет модуль элементов массива "
                  "на месте:"),
            ("code", "__global__ void abs_kernel(double *arr, int n) {\n"
                     "    int idx = blockIdx.x * blockDim.x + threadIdx.x;\n"
                     "    int offset = blockDim.x * gridDim.x;\n"
                     "    for (int i = idx; i < n; i += offset)\n"
                     "        arr[i] = fabs(arr[i]);\n"
                     "}"),
            ("p", "Функция main считывает n и вектор, проверяет корректность входных данных, "
                  "выделяет память на GPU (cudaMalloc), копирует данные (cudaMemcpy), "
                  "запускает ядро abs_kernel<<<256, 256>>>, проверяет ошибку запуска "
                  "(cudaGetLastError), копирует результат обратно, освобождает память и "
                  "выводит числа в формате %.10e."),
        ],
        "Результаты": res_items,
        "Выводы": [
            ("p", "Реализован простейший поэлементный алгоритм над вектором на GPU. Подобные "
                  "операции (поэлементная арифметика, нормализация, применение функции к "
                  "каждому элементу) — базовые блоки в линейной алгебре, обработке сигналов "
                  "и машинном обучении."),
            ("p", sp + "При малых n время работы ядра определяется накладными расходами "
                  "запуска, и CPU может оказаться не медленнее. При малом числе нитей "
                  "(<<<1, 32>>>) GPU используется лишь частично, с ростом числа блоков и "
                  "нитей время уменьшается, пока не будут загружены все мультипроцессоры. "
                  "Операция ограничена пропускной способностью памяти, а не вычислениями. "
                  "Кроме того, на практике заметную долю времени занимает копирование данных "
                  "между CPU и GPU, поэтому для одной такой операции перенос на GPU оправдан "
                  "только как часть более длинной цепочки вычислений."),
            ("p", "Сложность программирования невысокая. Основные трудности — установка и "
                  "настройка окружения CUDA (на машине разработчика нет видеокарты NVIDIA, "
                  "поэтому для отладки и замеров использовался Google Colab), а также "
                  "корректная обработка ошибок, чтобы программа ни при каких условиях не "
                  "завершалась аварийно."),
        ],
    }
    build(1, "Освоение программного обеспечения для работы с технологией CUDA. "
             "Примитивные операции над векторами.", sections,
          os.path.join(ROOT, "lab1", "lab1_report", "report_lab1.docx"))


# ---------- ЛР2 ----------

def lab2():
    props, sizes, rows, res_items = results_items(
        "bench2.txt", "",
        "Тест N — изображение N×N пикселей. Конфигурация <<<(bx,by),(tx,ty)>>> — "
        "двумерная сетка bx×by блоков по tx×ty нитей (от 1×32 до 1024×1024).")
    sp = speedup_text(sizes, rows) or ""
    shots = []
    if os.path.exists(os.path.join(RES, "in.png")):
        shots = [
            ("p", "Пример работы программы: исходное изображение и результат выделения "
                  "контуров методом Собеля."),
            ("img", os.path.join(RES, "in.png"), 7.5, "Рисунок 1 — исходное изображение"),
            ("img", os.path.join(RES, "out.png"), 7.5, "Рисунок 2 — результат работы программы"),
        ]
    else:
        shots = [("p", "[Скриншоты будут добавлены после запуска на GPU]")]
    sections = {
        "Условие": [
            ("p", "Цель работы — научиться использовать GPU для обработки изображений, "
                  "использовать текстурную память и двумерную сетку потоков. Изображение "
                  "задаётся бинарным файлом: ширина w и высота h (по 4 байта), затем построчно "
                  "значения пикселей по 4 байта (r, g, b, a). Используются только r, g, b; "
                  "допускается ошибка ±1; w, h < 2¹⁶. За границами изображение «расширяется», "
                  "дублируя граничные пиксели."),
            ("p", "Вариант 7. Выделение контуров методом Собеля. На первой строке задаётся путь "
                  "к исходному изображению, на второй — путь к конечному; w·h ≤ 10⁸."),
        ],
        "Программное и аппаратное обеспечение": [("p", t) for t in hw_text(
            props, read("sys.txt"),
            "Проверяющая система: nvcc 12.0, Ubuntu 24.04.1 LTS, NVIDIA GeForce GTX 1650 "
            "(compute capability 7.5, как и у GPU для замеров). Для перевода изображений "
            "в формат работы и обратно написан конвертер на Python (библиотека Pillow).")],
        "Метод решения": [
            ("p", "Для каждого пикселя вычисляется яркость Y = 0.299·R + 0.587·G + 0.114·B. "
                  "По окрестности 3×3 (w11…w33 — яркости соседей) считаются градиенты "
                  "оператора Собеля:"),
            ("code", "Gx = (w13 + 2·w23 + w33) − (w11 + 2·w21 + w31)\n"
                     "Gy = (w31 + 2·w32 + w33) − (w11 + 2·w12 + w13)\n"
                     "G  = min(255, sqrt(Gx² + Gy²))"),
            ("p", "Значение G записывается во все три цветовых канала результирующего пикселя "
                  "(альфа-канал — 0). Пиксели обрабатываются независимо, поэтому каждая нить "
                  "считает свои пиксели."),
            ("p", "Изображение размещается в текстурной памяти (cudaArray + текстурный объект). "
                  "Текстура кешируется и оптимизирована под двумерную локальность обращений, "
                  "что подходит для фильтра, читающего соседние пиксели. Режим адресации "
                  "cudaAddressModeClamp аппаратно возвращает граничный пиксель при выходе "
                  "координат за пределы изображения, что в точности реализует требуемое "
                  "«расширение» изображения без дополнительных проверок в ядре."),
            ("p", "Используется двумерная сетка: 16×16 блоков по 32×32 нити (число нитей "
                  "фиксировано). Нить с координатами (idx, idy) обрабатывает пиксели "
                  "(idx + i·offsetx, idy + j·offsety), где offsetx, offsety — размеры сетки "
                  "в нитях, что позволяет обработать изображение любого размера."),
            ("p", "Источники: лекции курса «Память CUDA», «Фильтры обработки изображений»; "
                  "CUDA C++ Programming Guide, раздел Texture Memory; "
                  "статья «Оператор Собеля» (ru.wikipedia.org)."),
        ],
        "Описание программы": [
            ("p", "Программа состоит из одного файла lab2.cu. Пиксель хранится во встроенном "
                  "векторном типе uchar4 (компоненты x, y, z, w соответствуют r, g, b, a)."),
            ("p", "Макросы CSC(call) и CHECK(cond, msg) обрабатывают ошибки CUDA API и "
                  "ввода-вывода: выводят «ERROR: …» в stderr и завершают программу с кодом 0. "
                  "Макрос Y(x, y) читает пиксель из текстуры (tex2D) и вычисляет его яркость "
                  "функцией bright (__device__)."),
            ("p", "Ядро sobel(cudaTextureObject_t tex, uchar4 *out, int w, int h):"),
            ("code", "__global__ void sobel(cudaTextureObject_t tex, uchar4 *out, int w, int h) {\n"
                     "    int idx = blockIdx.x * blockDim.x + threadIdx.x;\n"
                     "    int idy = blockIdx.y * blockDim.y + threadIdx.y;\n"
                     "    int offsetx = blockDim.x * gridDim.x;\n"
                     "    int offsety = blockDim.y * gridDim.y;\n"
                     "    for (int y = idy; y < h; y += offsety)\n"
                     "        for (int x = idx; x < w; x += offsetx) {\n"
                     "            float gx = Y(x+1,y-1) + 2*Y(x+1,y) + Y(x+1,y+1)\n"
                     "                     - Y(x-1,y-1) - 2*Y(x-1,y) - Y(x-1,y+1);\n"
                     "            float gy = Y(x-1,y+1) + 2*Y(x,y+1) + Y(x+1,y+1)\n"
                     "                     - Y(x-1,y-1) - 2*Y(x,y-1) - Y(x+1,y-1);\n"
                     "            unsigned char g = fminf(255, sqrtf(gx*gx + gy*gy));\n"
                     "            out[y * w + x] = make_uchar4(g, g, g, 0);\n"
                     "        }\n"
                     "}"),
            ("p", "Функция main считывает пути к файлам, загружает изображение, копирует его "
                  "в cudaArray (cudaMemcpy2DToArray), создаёт текстурный объект "
                  "(cudaCreateTextureObject) с точечной фильтрацией и режимом clamp, выделяет "
                  "глобальную память под результат, запускает ядро "
                  "sobel<<<dim3(16, 16), dim3(32, 32)>>>, копирует результат на CPU, "
                  "освобождает ресурсы GPU и записывает выходной файл."),
        ],
        "Результаты": res_items + shots,
        "Выводы": [
            ("p", "Реализовано выделение контуров методом Собеля на GPU. Оператор Собеля "
                  "применяется в компьютерном зрении как этап предобработки: поиск границ "
                  "объектов, детектор Канни, сегментация, распознавание образов, обработка "
                  "медицинских и спутниковых снимков."),
            ("p", sp + "Обработка изображения хорошо распараллеливается: каждый пиксель "
                  "считается независимо, поэтому на средних и больших изображениях GPU "
                  "многократно быстрее CPU. При малом числе нитей (<<<(1,1),(32,1)>>>) "
                  "видеокарта почти не загружена, с ростом размера сетки время падает до "
                  "насыщения всех мультипроцессоров. Использование текстурной памяти "
                  "упрощает обработку границ (режим clamp) и ускоряет чтение соседних "
                  "пикселей за счёт кеша."),
            ("p", "Сложность программирования средняя: нужно разобраться с API текстурных "
                  "объектов (в CUDA 12 устаревшие текстурные ссылки удалены), двумерной "
                  "индексацией и бинарным форматом изображений, для которого пришлось "
                  "написать конвертер. Для отладки формулы были проверены на примерах "
                  "из задания."),
        ],
    }
    build(2, "Обработка изображений на GPU. Фильтры.", sections,
          os.path.join(ROOT, "lab2", "lab2_report", "report_lab2.docx"),
          course="Технологии параллельного программирования")


# ---------- ЛР3 ----------

def lab3():
    props, sizes, rows, res_items = results_items(
        "bench3.txt", "n = ",
        "n — число пикселей изображения, 8 классов. Конфигурация <<<a, b>>> — "
        "a блоков по b нитей.")
    sp = speedup_text(sizes, rows) or ""
    if os.path.exists(os.path.join(RES, "in3.png")):
        shots = [
            ("p", "Пример работы программы: исходное изображение и результат классификации "
                  "на 5 классов (каждый класс показан своим цветом; выборки по 50 пикселей)."),
            ("img", os.path.join(RES, "in3.png"), 8, "Рисунок 1 — исходное изображение"),
            ("img", os.path.join(RES, "out3.png"), 8, "Рисунок 2 — результат классификации"),
        ]
    else:
        shots = [("p", "[Скриншоты будут добавлены после запуска на GPU]")]
    sections = {
        "Условие": [
            ("p", "Цель работы — научиться использовать GPU для классификации и кластеризации "
                  "изображений, использовать константную память и одномерную сетку потоков. "
                  "Формат изображений — как в ЛР2. В результирующем изображении на месте "
                  "альфа-канала записывается номер класса пикселя; если пиксель можно отнести "
                  "к нескольким классам, выбирается класс с наименьшим номером."),
            ("p", "Вариант 1. Метод максимального правдоподобия. Входные данные: путь к исходному "
                  "и конечному изображению, число классов nc, затем nc строк: число пикселей "
                  "выборки npj и npj пар координат. nc ≤ 32, npj ≤ 2¹⁹, w·h ≤ 4·10⁸. "
                  "Номер класса пикселя p: jc = argmaxⱼ [−(p − avgⱼ)ᵀ · covⱼ⁻¹ · (p − avgⱼ) − ln|det(covⱼ)|], "
                  "где avgⱼ и covⱼ — вектор средних и ковариационная матрица выборки j."),
        ],
        "Программное и аппаратное обеспечение": [("p", t) for t in hw_text(
            props, read("sys.txt"),
            "Проверяющая система: nvcc 12.0, Ubuntu 24.04.1 LTS, NVIDIA GeForce GTX 1650 "
            "(compute capability 7.5, как и у GPU для замеров).")],
        "Метод решения": [
            ("p", "По каждой выборке вычисляются вектор средних и ковариационная матрица:"),
            ("code", "avgj = (1 / npj) · Σ psi\n"
                     "covj = (1 / (npj − 1)) · Σ (psi − avgj)(psi − avgj)ᵀ"),
            ("p", "где psi = (r, g, b)ᵀ — пиксель выборки. В программе суммы Σ psi и Σ psi·psiᵀ "
                  "накапливаются за один проход при чтении координат, а ковариация "
                  "находится как covj = (Σ psi·psiᵀ − npj·avgj·avgjᵀ) / (npj − 1). Затем для каждой матрицы 3×3 "
                  "находится обратная (через алгебраические дополнения и определитель) и "
                  "логарифм модуля определителя ln|det(covⱼ)|. "
                  "Эти вычисления занимают мало времени (не более 32 классов) и выполняются "
                  "на CPU."),
            ("p", "Классификация — основная работа: для каждого из w·h пикселей и каждого класса "
                  "вычисляется величина (p − avgⱼ)ᵀ covⱼ⁻¹ (p − avgⱼ) + ln|det(covⱼ)| и "
                  "выбирается класс с минимальным значением (что равносильно максимуму "
                  "дискриминантной функции со знаком минус). Метод следует из правила Байеса "
                  "в предположении, что цвета каждого класса имеют нормальное распределение: "
                  "первое слагаемое — расстояние Махаланобиса (учёт разброса и корреляции "
                  "цветов), второе учитывает «объём» класса. При равенстве остаётся меньший "
                  "номер, так как сравнение строгое."),
            ("p", "Параметры классов (средние, обратные матрицы и логарифмы определителей) одинаковы для всех нитей и "
                  "только читаются, поэтому они размещаются в константной памяти: она "
                  "кешируется, и при одновременном обращении нитей варпа к одному адресу "
                  "значение рассылается всем нитям за одно чтение. Пиксели обрабатываются "
                  "одномерной сеткой из 256 блоков по 256 нитей, каждая нить обрабатывает "
                  "пиксели с шагом, равным общему числу нитей."),
            ("p", "Источники: лекции курса «Классификация», «Память CUDA»; "
                  "CUDA C++ Programming Guide, раздел Constant Memory."),
        ],
        "Описание программы": [
            ("p", "Программа состоит из одного файла lab3.cu. Пиксели хранятся в типе uchar4 "
                  "(x, y, z, w — r, g, b, a)."),
            ("p", "В константной памяти объявлены массивы __constant__ double c_avg[32][3] "
                  "(векторы средних), c_inv[32][9] (обратные ковариационные матрицы) и "
                  "c_logdet[32] (ln|det(cov)|). "
                  "Макросы CSC и CHECK обрабатывают ошибки: «ERROR: …» в stderr и выход "
                  "с кодом 0."),
            ("p", "Ядро classify(uchar4 *data, int n, int nc) записывает номер класса "
                  "в альфа-канал каждого пикселя:"),
            ("code", "__global__ void classify(uchar4 *data, int n, int nc) {\n"
                     "    int idx = blockIdx.x * blockDim.x + threadIdx.x;\n"
                     "    int offset = blockDim.x * gridDim.x;\n"
                     "    for (int i = idx; i < n; i += offset) {\n"
                     "        uchar4 p = data[i];\n"
                     "        int best = 0; double best_d = 0;\n"
                     "        for (int j = 0; j < nc; j++) {\n"
                     "            double d[3] = {p.x - c_avg[j][0], p.y - c_avg[j][1],\n"
                     "                           p.z - c_avg[j][2]};\n"
                     "            double dist = c_logdet[j];\n"
                     "            for (int r = 0; r < 3; r++)\n"
                     "                for (int c = 0; c < 3; c++)\n"
                     "                    dist += d[r] * c_inv[j][r * 3 + c] * d[c];\n"
                     "            if (j == 0 || dist < best_d) { best = j; best_d = dist; }\n"
                     "        }\n"
                     "        data[i].w = best;\n"
                     "    }\n"
                     "}"),
            ("p", "Функция main считывает пути и изображение, затем выборки классов (накапливая "
                  "суммы для среднего и ковариации за один проход), считает "
                  "средние, ковариационные и обратные матрицы, логарифмы определителей, копирует их в константную "
                  "память (cudaMemcpyToSymbol), копирует изображение в глобальную память, "
                  "запускает classify<<<256, 256>>>, копирует результат обратно и записывает "
                  "выходной файл."),
        ],
        "Результаты": res_items + shots,
        "Выводы": [
            ("p", "Реализована классификация пикселей изображения методом максимального "
                  "правдоподобия на GPU. Такие методы используются при обработке спутниковых и "
                  "аэрофотоснимков (классификация типов земной поверхности: вода, лес, поля, "
                  "застройка), в медицинской визуализации, при сегментации изображений по цвету "
                  "и в системах технического зрения."),
            ("p", sp + "Каждый пиксель классифицируется независимо, поэтому задача хорошо "
                  "распараллеливается; объём вычислений на пиксель пропорционален числу "
                  "классов, и GPU даёт значительное ускорение на больших изображениях. "
                  "Константная память эффективна, так как все нити варпа одновременно читают "
                  "одни и те же параметры класса. При малом числе нитей (<<<1, 32>>>) "
                  "видеокарта загружена слабо, с ростом сетки время уменьшается до насыщения "
                  "мультипроцессоров."),
            ("p", "Сложность программирования невысокая. Основные моменты — корректное "
                  "вычисление ковариационной и обратной матриц, порядок координат во входных "
                  "данных (x — столбец, y — строка) и выбор класса с наименьшим номером при "
                  "равенстве расстояний. Корректность проверена на примерах из задания."),
        ],
    }
    build(3, "Классификация и кластеризация изображений на GPU.", sections,
          os.path.join(ROOT, "lab3", "lab3_report", "report_lab3.docx"),
          course="Технологии параллельного программирования")


if __name__ == "__main__":
    lab1()
    lab2()
    lab3()
