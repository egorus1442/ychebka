"""Статистика корпуса: по источникам и в целом. Пишет data/stats.json и печатает таблицу."""
import json
import re
from collections import Counter, defaultdict
from statistics import mean, median

from extract import DOCS_PATH

WORD = re.compile(r"[\w-]+", re.U)
CYR = re.compile(r"[а-яё]", re.I)
LAT = re.compile(r"[a-z]", re.I)


def describe(docs):
    raw = [d["raw_bytes"] for d in docs]
    txt = [d["text_bytes"] for d in docs]
    words = [len(WORD.findall(d["text"])) for d in docs]
    cyr = sum(len(CYR.findall(d["text"])) for d in docs)
    lat = sum(len(LAT.findall(d["text"])) for d in docs)
    return {
        "docs": len(docs),
        "raw_bytes_total": sum(raw),
        "raw_bytes_avg": round(mean(raw)),
        "text_bytes_total": sum(txt),
        "text_bytes_avg": round(mean(txt)),
        "text_chars_avg": round(mean(d["text_chars"] for d in docs)),
        "words_total": sum(words),
        "words_avg": round(mean(words)),
        "words_median": median(words),
        "words_min": min(words),
        "words_max": max(words),
        "sections_avg": round(mean(len(d["sections"]) for d in docs), 1),
        "text_to_raw_ratio": round(sum(txt) / sum(raw), 4),
        "cyrillic_share": round(cyr / max(cyr + lat, 1), 4),
        "habitat": dict(Counter(d["habitat"] for d in docs)),
        "with_taxonomy": sum(1 for d in docs if d["taxonomy"]),
        "with_latin_name": sum(1 for d in docs if d["latin_name"]),
    }


def kb(n):
    return f"{n / 1024:,.1f} KB"


def main():
    with DOCS_PATH.open(encoding="utf-8") as f:
        docs = [json.loads(line) for line in f]
    groups = defaultdict(list)
    for d in docs:
        groups[d["source"]].append(d)

    stats = {name: describe(ds) for name, ds in groups.items()}
    stats["total"] = describe(docs)
    with open("data/stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    rows = [
        ("Документов", lambda s: s["docs"]),
        ("Сырые HTML, всего", lambda s: kb(s["raw_bytes_total"])),
        ("Сырой HTML, в среднем", lambda s: kb(s["raw_bytes_avg"])),
        ("Текст, всего", lambda s: kb(s["text_bytes_total"])),
        ("Текст, в среднем на документ", lambda s: kb(s["text_bytes_avg"])),
        ("Доля текста в HTML", lambda s: f"{s['text_to_raw_ratio']:.1%}"),
        ("Слов, всего", lambda s: s["words_total"]),
        ("Слов, в среднем", lambda s: s["words_avg"]),
        ("Слов, медиана / мин / макс", lambda s: f"{s['words_median']} / {s['words_min']} / {s['words_max']}"),
        ("Разделов, в среднем", lambda s: s["sections_avg"]),
        ("Доля кириллицы", lambda s: f"{s['cyrillic_share']:.1%}"),
        ("Тип воды", lambda s: ", ".join(f"{k}={v}" for k, v in sorted(s["habitat"].items()))),
        ("С таксономией / латынью", lambda s: f"{s['with_taxonomy']} / {s['with_latin_name']}"),
    ]
    names = list(stats)
    print("| Показатель | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    for label, fn in rows:
        print(f"| {label} | " + " | ".join(str(fn(stats[n])) for n in names) + " |")


if __name__ == "__main__":
    main()
