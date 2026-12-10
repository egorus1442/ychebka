"""Извлекает текст и метаданные из сырых HTML в data/docs.jsonl.

Дополнительно кладёт чистый текст каждого документа в data/text/<source>/<id>.txt.
В конец docs.jsonl дописываются статьи, собранные bulk_wikipedia.py.
"""
import json
from pathlib import Path

from fishcorpus.sources import SOURCES

RAW_DIR = Path("data/raw")
DOCS_PATH = Path("data/docs.jsonl")
TEXT_DIR = Path("data/text")
BULK_DOCS = Path("data/bulk/docs.jsonl")


def load_index(path: Path) -> dict:
    """Читает приложенный к корпусу список сырых документов."""
    with path.open(encoding="utf-8") as f:
        return {row["url"]: row for row in map(json.loads, f)}


def main():
    n = 0
    with DOCS_PATH.open("w", encoding="utf-8") as out:
        for name, source in SOURCES.items():
            index = load_index(RAW_DIR / name / "index.jsonl")
            (TEXT_DIR / name).mkdir(parents=True, exist_ok=True)
            for i, rec in enumerate(index.values(), 1):
                html = (RAW_DIR / name / rec["file"]).read_text(encoding="utf-8")
                try:
                    doc = source.parse(html, rec["url"])
                except Exception as e:
                    print(f"  ! parse error {rec['url']}: {e!r}")
                    continue
                doc_id = f"{name}-{i:05d}"
                doc = {
                    "id": doc_id,
                    **doc,
                    "raw_file": f"{RAW_DIR}/{name}/{rec['file']}",
                    "raw_bytes": rec["bytes"],
                    "text_bytes": len(doc["text"].encode("utf-8")),
                    "text_chars": len(doc["text"]),
                    "fetched_at": rec["fetched_at"],
                }
                (TEXT_DIR / name / f"{doc_id}.txt").write_text(doc["text"], encoding="utf-8")
                out.write(json.dumps(doc, ensure_ascii=False) + "\n")
                n += 1
        # Статьи, собранные bulk_wikipedia.py: уже разобраны, тексты уже в data/text.
        if BULK_DOCS.exists():
            with BULK_DOCS.open(encoding="utf-8") as f:
                for line in f:
                    out.write(line)
                    n += 1
    print(f"{n} docs -> {DOCS_PATH}")


if __name__ == "__main__":
    main()
