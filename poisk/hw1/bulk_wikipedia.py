"""Массовый сбор статей о рыбах из русской Википедии.

  python bulk_wikipedia.py titles   # обход дерева категорий -> data/bulk/titles.txt
  python bulk_wikipedia.py fetch    # скачивание и разбор страниц -> data/bulk/docs.jsonl

Оба этапа можно прерывать: состояние сохраняется в data/bulk/, повторный
запуск продолжает с места остановки. Сырой HTML не хранится (≈10 тыс.
страниц по 100–300 KB), в docs.jsonl записывается только его размер.
Тексты пишутся туда же, где лежат остальные: data/text/wikipedia/<id>.txt.
"""
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

from extract import DOCS_PATH, TEXT_DIR
from fishcorpus.sources import wikipedia

ROOTS = ["Рыбы"]
MAX_DEPTH = 10
# Ветки дерева «Рыбы», которые уводят от рыб к людям, организациям и символике.
EXCLUDE = re.compile(r"Министр|Министерств|компании|организации|Персоналии|Спортсмены|Гербы|"
                     r"Фильмы|Мультфильмы|Акулий торнадо|Браконьерство|суда|по странам|Рыболовство в ")
WORKERS = 4
API = "https://ru.wikipedia.org/w/api.php"
UA = "FishSearchStudentCrawler/1.0 (MAI educational project; https://github.com/toshunster/MAI-IR) python-requests"

BULK = Path("data/bulk")
STATE = BULK / "titles_state.json"
TITLES = BULK / "titles.txt"
CATS = BULK / "categories.txt"
BULK_DOCS = BULK / "docs.jsonl"

session = requests.Session()
session.headers["User-Agent"] = UA


def get(url, **kw):
    """GET с повторами: 429 и сетевые ошибки ждут с нарастающей паузой."""
    for attempt in range(8):
        try:
            r = session.get(url, timeout=30, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            if isinstance(e, requests.HTTPError) and "HTTP 4" in str(e) and "429" not in str(e):
                raise
            pause = min(60, 3 * 2 ** attempt)
            print(f"  повтор через {pause} с: {e}", flush=True)
            time.sleep(pause)
    raise RuntimeError(f"не удалось скачать {url}")


def collect_titles():
    BULK.mkdir(parents=True, exist_ok=True)
    if STATE.exists():
        st = json.loads(STATE.read_text(encoding="utf-8"))
    else:
        st = {"queue": [[f"Категория:{r}", 0] for r in ROOTS],
              "cats": {f"Категория:{r}": 0 for r in ROOTS}, "pages": []}
    pages = set(st["pages"])
    done = 0
    while st["queue"]:
        cat, depth = st["queue"].pop(0)
        params = {"action": "query", "format": "json", "list": "categorymembers",
                  "cmtitle": cat, "cmlimit": "500", "cmtype": "page|subcat"}
        while True:
            time.sleep(0.2)
            d = get(API, params=params).json()
            for m in d["query"]["categorymembers"]:
                if m["ns"] == 0:
                    pages.add(m["title"])
                elif (m["ns"] == 14 and m["title"] not in st["cats"] and depth < MAX_DEPTH
                      and not EXCLUDE.search(m["title"])):
                    st["cats"][m["title"]] = depth + 1
                    st["queue"].append([m["title"], depth + 1])
            if "continue" not in d:
                break
            params["cmcontinue"] = d["continue"]["cmcontinue"]
        done += 1
        if done % 20 == 0 or not st["queue"]:
            st["pages"] = sorted(pages)
            STATE.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
            print(f"категорий {len(st['cats'])}, в очереди {len(st['queue'])}, статей {len(pages)}", flush=True)
    TITLES.write_text("\n".join(sorted(pages)) + "\n", encoding="utf-8")
    CATS.write_text("".join(f"{d}\t{c}\n" for c, d in sorted(st["cats"].items(), key=lambda x: (x[1], x[0]))),
                    encoding="utf-8")
    print(f"готово: {len(pages)} статей из {len(st['cats'])} категорий -> {TITLES}")


def existing_titles():
    """Заголовки, уже лежащие в корпусе из data/raw (их повторно не качаем)."""
    if not DOCS_PATH.exists():
        return set()
    with DOCS_PATH.open(encoding="utf-8") as f:
        return {d["title"] for d in map(json.loads, f) if d["source"] == wikipedia.NAME and "bulk" not in d}


def fetch_all():
    titles = [t for t in TITLES.read_text(encoding="utf-8").split("\n") if t]
    skip = existing_titles()
    titles = [t for t in titles if t not in skip]
    first_id = len(skip) + 1
    jobs = [(f"{wikipedia.NAME}-{first_id + i:05d}", t) for i, t in enumerate(titles)]

    done = set()
    if BULK_DOCS.exists():
        with BULK_DOCS.open(encoding="utf-8") as f:
            done = {json.loads(line)["id"] for line in f}
    jobs = [j for j in jobs if j[0] not in done]
    print(f"к скачиванию {len(jobs)} статей (уже есть {len(done)}, пропущено как дубли {len(skip)})")

    out_dir = TEXT_DIR / wikipedia.NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    out = BULK_DOCS.open("a", encoding="utf-8")
    counter = {"ok": 0, "err": 0}
    t0 = time.time()

    def work(job):
        doc_id, title = job
        url = f"{wikipedia.BASE}/wiki/{quote(title.replace(' ', '_'))}"
        try:
            r = get(url)
            doc = wikipedia.parse(r.text, url)
        except Exception as e:
            with lock:
                counter["err"] += 1
                print(f"  ! {title}: {e!r}", flush=True)
            return
        doc = {
            "id": doc_id, **doc,
            "raw_file": "", "raw_bytes": len(r.content),
            "text_bytes": len(doc["text"].encode("utf-8")), "text_chars": len(doc["text"]),
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "bulk": True,
        }
        (out_dir / f"{doc_id}.txt").write_text(doc["text"], encoding="utf-8")
        with lock:
            out.write(json.dumps(doc, ensure_ascii=False) + "\n")
            out.flush()
            counter["ok"] += 1
            n = counter["ok"]
            if n % 200 == 0:
                rate = n / (time.time() - t0)
                print(f"  {n}/{len(jobs)}  {rate:.1f} стр/с, осталось ~{(len(jobs) - n) / rate / 60:.0f} мин", flush=True)

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(work, jobs))
    out.close()
    print(f"готово: скачано {counter['ok']}, ошибок {counter['err']} -> {BULK_DOCS}")


if __name__ == "__main__":
    {"titles": collect_titles, "fetch": fetch_all}[sys.argv[1] if len(sys.argv) > 1 else "titles"]()
