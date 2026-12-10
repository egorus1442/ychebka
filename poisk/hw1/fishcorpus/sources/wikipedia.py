"""Выделение текста и метаданных из статьи русской Википедии."""

from ..habitat import detect
from .base import clean_text, collect_sections, full_text, soup

NAME = "wikipedia"
BASE = "https://ru.wikipedia.org"
STOP_HEADINGS = {"Примечания", "Литература", "Ссылки", "См. также", "Источники", "Комментарии"}


def _parse_infobox(box):
    taxonomy, latin = [], ""
    if box is None:
        return taxonomy, latin
    for row in box.select(".ts-Taxonomy-rang-row"):
        label = row.select_one(".ts-Taxonomy-rang-label")
        name = row.select_one(".ts-Taxonomy-rang-name")
        if label and name:
            taxonomy.append([label.get_text(strip=True).rstrip(":"), clean_text(name.get_text(" ", strip=True))])
    rows = box.find_all("tr")
    for i, tr in enumerate(rows):
        if tr.get_text(" ", strip=True) == "Международное научное название" and i + 1 < len(rows):
            latin = clean_text(rows[i + 1].get_text(" ", strip=True))
            break
    return taxonomy, latin


def parse(html: str, url: str) -> dict:
    s = soup(html)
    title = s.select_one("#firstHeading").get_text(" ", strip=True)
    content = s.select_one("#mw-content-text .mw-parser-output")

    taxonomy, latin = _parse_infobox(content.select_one("table.infobox"))

    for junk in content.select("sup.reference, .mw-editsection, .noprint, style, .mw-empty-elt, .reference"):
        junk.decompose()
    sections = collect_sections(content, stop_headings=STOP_HEADINGS)

    categories = [a.get_text(strip=True) for a in s.select("#mw-normal-catlinks li a")]
    lastmod = s.select_one("#footer-info-lastmod")
    text = full_text(title, sections)
    habitat, habitat_from = detect(categories, text)

    return {
        "source": NAME,
        "url": url,
        "title": title,
        "description": "",
        "author": "",
        "published": "",
        "modified": lastmod.get_text(" ", strip=True) if lastmod else "",
        "latin_name": latin,
        "taxonomy": taxonomy,
        "tags": categories,
        "habitat": habitat,
        "habitat_from": habitat_from,
        "sections": sections,
        "text": text,
    }
