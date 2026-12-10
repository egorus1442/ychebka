import argparse
import csv
import math
import os
import re
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

TARGET_WORDS = ["что", "как"]
TARGET_PUNCT_NAME = "dash"
MATTR_WINDOW = 100
TTR_FRAGMENT = 200
EXTRA_WORDS = ["и", "в", "не", "но", "однако", "я", "это", "оно", "данный", "если", "можно"]

TEXTS = [
    ("my_1", "Мой текст 1"),
    ("my_2", "Мой текст 2"),
    ("ai_draft", "ИИ-эссе"),
    ("ai_final", "Новое эссе"),
]

WORD_RE = re.compile(r"[a-zа-я0-9]+(?:-[a-zа-я0-9]+)*")

PUNCT = {
    "dash": r"[—–]|(?<=\s)-(?=\s)",
    "hyphen": r"(?<=\w)-(?=\w)",
    "comma": r",",
    "colon": r":",
    "semicolon": r";",
    "ellipsis": r"…|\.{3}",
    "question": r"\?",
    "exclam": r"!",
    "parenthesis": r"\(",
    "quotes": r"[«\"]",
}

ABBREVIATIONS = {
    "т", "е", "д", "п", "др", "см", "г", "гг", "в", "вв", "стр", "рис", "им", "ул",
    "пр", "напр", "тыс", "млн", "млрд", "руб", "проф", "акад", "доц", "т.е", "т.д", "т.п",
}


def normalize(text: str) -> str:
    return text.lower().replace("ё", "е")


def tokenize(text: str):
    return WORD_RE.findall(normalize(text))


def split_sentences(text: str):
    text = text.replace("\r", "")
    sentences = []
    for paragraph in re.split(r"\n\s*\n|\n", text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        start = 0
        for m in re.finditer(r"(\.{3}|…|[.!?]+)([»\")]*)(\s+)", paragraph):
            end_mark = m.group(1)
            nxt = paragraph[m.end():m.end() + 1]
            before = paragraph[start:m.start()]
            last_word = re.findall(r"[\wЁё]+$", before)
            last_word = last_word[0] if last_word else ""

            if end_mark == ".":
                if normalize(last_word) in ABBREVIATIONS and not nxt.isupper():
                    continue
                if len(last_word) == 1 and last_word.isupper():
                    continue
                if normalize(last_word) in {"т", "др", "пр"} and nxt.isupper():
                    pass
            if end_mark in ("...", "…") and nxt and nxt.islower():
                continue
            if nxt and not (nxt.isupper() or nxt.isdigit() or nxt in "«\"—–-("):
                continue
            sentences.append(paragraph[start:m.end(2)].strip())
            start = m.end()
        tail = paragraph[start:].strip()
        if tail:
            sentences.append(tail)
    return [s for s in sentences if tokenize(s)]


def mattr(tokens, window):
    if len(tokens) < window:
        return len(set(tokens)) / len(tokens) if tokens else 0.0
    counts = Counter(tokens[:window])
    values = [len(counts) / window]
    for i in range(window, len(tokens)):
        counts[tokens[i]] += 1
        old = tokens[i - window]
        counts[old] -= 1
        if counts[old] == 0:
            del counts[old]
        values.append(len(counts) / window)
    return sum(values) / len(values)


def heaps_curve(tokens):
    seen, curve = set(), []
    for t in tokens:
        seen.add(t)
        curve.append(len(seen))
    return curve


def heaps_fit(tokens):
    curve = heaps_curve(tokens)
    n = np.arange(1, len(curve) + 1)
    beta, logk = np.polyfit(np.log(n), np.log(curve), 1)
    return math.exp(logk), beta


def analyze(name, text):
    tokens = tokenize(text)
    sents = split_sentences(text)
    sent_lens = [len(tokenize(s)) for s in sents]
    n_words, m = len(tokens), len(sents)
    freq = Counter(tokens)
    mean_s = n_words / m if m else 0
    sd_s = (sum((x - mean_s) ** 2 for x in sent_lens) / m) ** 0.5 if m else 0
    k, beta = heaps_fit(tokens)
    frag = tokens[:TTR_FRAGMENT]

    row = {
        "text": name,
        "chars_no_spaces": len(re.sub(r"\s", "", text)),
        "chars_with_spaces": len(text.strip()),
        "N": n_words,
        "V": len(freq),
        "TTR": round(len(freq) / n_words, 4),
        f"TTR_first{TTR_FRAGMENT}": round(len(set(frag)) / len(frag), 4),
        f"MATTR_{MATTR_WINDOW}": round(mattr(tokens, MATTR_WINDOW), 4),
        "sentences": m,
        "mean_sentence": round(mean_s, 2),
        "sd_sentence": round(sd_s, 2),
        "CV_sentence": round(sd_s / mean_s, 3) if mean_s else 0,
        "min_sentence": min(sent_lens) if sent_lens else 0,
        "max_sentence": max(sent_lens) if sent_lens else 0,
        "paragraphs": len([p for p in text.split("\n") if p.strip()]),
        "Heaps_K": round(k, 3),
        "Heaps_beta": round(beta, 3),
    }
    for w in TARGET_WORDS + [w for w in EXTRA_WORDS if w not in TARGET_WORDS]:
        row[f"count_{w}"] = freq[w]
        row[f"{w}_per_1000"] = round(freq[w] / n_words * 1000, 2)
    for p, rx in PUNCT.items():
        c = len(re.findall(rx, text))
        row[f"count_{p}"] = c
        row[f"{p}_per_1000"] = round(c / n_words * 1000, 2)
    return row, tokens, sents, sent_lens, freq


def save_csv(path, rows, fieldnames=None):
    fieldnames = fieldnames or list(rows[0].keys())
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(here, "texts"))
    ap.add_argument("--out", default=os.path.join(here, "results"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    rows, all_tokens, labels = [], {}, {}
    for name, label in TEXTS:
        path = os.path.join(args.dir, f"{name}.txt")
        if not os.path.exists(path):
            if name != "ai_final":
                raise SystemExit(f"Не найден обязательный файл: {path}")
            print("ai_final.txt не найден — анализируются три текста (первый запуск).")
            continue
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        row, tokens, sents, lens, freq = analyze(name, text)
        rows.append(row)
        all_tokens[name], labels[name] = tokens, label

        save_csv(os.path.join(args.out, f"sentences_{name}.csv"),
                 [{"n": i + 1, "words": l, "sentence": s} for i, (s, l) in enumerate(zip(sents, lens))])
        save_csv(os.path.join(args.out, f"freq_{name}.csv"),
                 [{"rank": r + 1, "word": w, "count": c, "per_1000": round(c / len(tokens) * 1000, 2)}
                  for r, (w, c) in enumerate(freq.most_common())])

    save_csv(os.path.join(args.out, "summary.csv"), rows)

    keys = [k for k in rows[0] if k != "text"]
    comp = [{"Показатель": k, **{labels[r["text"]]: r[k] for r in rows}} for k in keys]
    save_csv(os.path.join(args.out, "comparison.csv"), comp)

    L = min(len(t) for t in all_tokens.values())
    colors = {"my_1": "#7f8c8d", "my_2": "#bdc3c7", "ai_draft": "#c0392b", "ai_final": "#1f618d"}
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
    for name, tokens in all_tokens.items():
        frag = tokens[:L]
        counts = sorted(Counter(frag).values(), reverse=True)
        ax1.loglog(range(1, len(counts) + 1), counts, label=labels[name], color=colors[name], lw=2)
        ax2.plot(range(1, L + 1), heaps_curve(frag), label=labels[name], color=colors[name], lw=2)
    ax1.set(title=f"Ранговые частоты (закон Ципфа), первые {L} слов",
            xlabel="Ранг слова r", ylabel="Частота f")
    ax2.set(title=f"Накопление словаря (закон Хипса), первые {L} слов",
            xlabel="Число слов n", ylabel="Различных слов V(n)")
    for ax in (ax1, ax2):
        ax.grid(alpha=0.3)
        ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "graphs.png"), dpi=150)

    print(f"Фрагмент для графиков: первые {L} слов")
    print(f"Основное сравнение: слова {TARGET_WORDS}, знак '{TARGET_PUNCT_NAME}'\n")
    main_keys = ["chars_no_spaces", "N", "V", f"TTR_first{TTR_FRAGMENT}", f"MATTR_{MATTR_WINDOW}",
                 "sentences", "mean_sentence", "CV_sentence"] + \
                [f"{w}_per_1000" for w in TARGET_WORDS] + [f"{TARGET_PUNCT_NAME}_per_1000"]
    print("{:<22}".format("Показатель") + "".join("{:>14}".format(labels[r["text"]]) for r in rows))
    for k in main_keys:
        print("{:<22}".format(k) + "".join("{:>14}".format(r[k]) for r in rows))
    print(f"\nРезультаты сохранены в {args.out}")


if __name__ == "__main__":
    main()
