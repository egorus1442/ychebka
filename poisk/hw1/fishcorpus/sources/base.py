import re

from bs4 import BeautifulSoup, Tag

HEADING_TAGS = {"h2", "h3", "h4"}
TEXT_TAGS = {"p", "ul", "ol", "dl", "blockquote"}

_WS = re.compile(r"[ \t\u00a0\u200b]+")
_SPACE_BEFORE = re.compile(r" +([,.;:!?)\]»])")
_SPACE_AFTER = re.compile(r"([(\[«]) +")


def clean_text(s: str) -> str:
    lines = []
    for line in s.splitlines():
        line = _WS.sub(" ", line).strip()
        line = _SPACE_AFTER.sub(r"\1", _SPACE_BEFORE.sub(r"\1", line))
        if line:
            lines.append(line)
    return "\n".join(lines)


def _block_text(el: Tag) -> str:
    if el.name in ("ul", "ol"):
        items = [li.get_text(" ", strip=True) for li in el.find_all("li", recursive=False)]
        return "\n".join(f"- {x}" for x in items if x)
    return el.get_text(" ", strip=True)


def collect_sections(container: Tag, stop_headings=(), skip_classes=(), ignore_heading=None):
    """Разбивает контейнер статьи на разделы [{heading, level, text}] по h2-h4.

    Обход идёт по детям контейнера с заходом в <section> (так размечает
    Parsoid в Википедии); заголовок может быть обёрнут в div.mw-heading.
    Заголовки, подходящие под ignore_heading, не открывают новый раздел.
    """
    sections = [{"heading": "", "level": 1, "paras": []}]

    def walk(node) -> bool:
        for el in node.children:
            if not isinstance(el, Tag):
                continue
            if skip_classes and set(el.get("class") or ()) & set(skip_classes):
                continue
            if el.name == "section":
                if not walk(el):
                    return False
                continue
            heading = el if el.name in HEADING_TAGS else None
            if heading is None and el.name == "div":
                heading = el.find(list(HEADING_TAGS), recursive=False)
            if heading is not None:
                title = heading.get_text(" ", strip=True)
                if title in stop_headings:
                    return False
                if not (ignore_heading and ignore_heading.search(title)):
                    sections.append({"heading": title, "level": int(heading.name[1]), "paras": []})
                continue
            if el.name in TEXT_TAGS:
                text = clean_text(_block_text(el))
                if text:
                    sections[-1]["paras"].append(text)
        return True

    walk(container)
    result = []
    for s in sections:
        text = "\n".join(s["paras"])
        if text:
            result.append({"heading": s["heading"], "level": s["level"], "text": text})
    return result


def full_text(title: str, sections) -> str:
    parts = [title]
    for s in sections:
        if s["heading"]:
            parts.append(s["heading"])
        parts.append(s["text"])
    return "\n\n".join(parts)


def soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")
