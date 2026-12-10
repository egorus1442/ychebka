"""Поисковый робот. Запуск: python robot.py config.yaml"""

import argparse
import hashlib
import signal
import sqlite3
import time
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, unquote, urljoin, urlsplit, urlunsplit

import requests
import yaml
from bs4 import BeautifulSoup


# -----------------------------------------------------------------------------
# 1. Нормализация URL
# -----------------------------------------------------------------------------
def normalize_url(url: str) -> str:
    """Приводит разные варианты одного адреса к единому виду.

    Например, имя сайта переводится в нижний регистр, часть после # удаляется,
    русские буквы кодируются, а GET-параметры сортируются. Благодаря этому один
    документ не попадёт в базу несколько раз под немного разными адресами.
    """
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()

    # Стандартные порты 80 и 443 можно не хранить в URL.
    port = parts.port
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        host += f":{port}"

    path = quote(unquote(parts.path or "/"), safe="/%:@-._~!$&'()*+,;=")
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)), doseq=True)
    return urlunsplit((scheme, host, path, query, ""))


# -----------------------------------------------------------------------------
# 2. HTTP-клиент: задержка, тайм-аут и повторные попытки
# -----------------------------------------------------------------------------
class HttpClient:
    """Небольшая обёртка над requests с настройками из секции logic YAML."""

    def __init__(self, logic: dict):
        # Все значения берутся из конфига; справа указаны значения по умолчанию.
        self.delay = float(logic.get("delay_seconds", 1))
        self.timeout = float(logic.get("timeout_seconds", 30))
        self.retries = int(logic.get("retry_count", 3))
        self.last_request = 0.0

        # Session повторно использует сетевое соединение и хранит общий User-Agent.
        self.session = requests.Session()
        self.session.headers["User-Agent"] = logic.get(
            "user_agent", "FishSearchStudentCrawler/1.0 (MAI educational project; https://github.com/toshunster/MAI-IR)"
        )

    def get(self, url: str, **kwargs) -> requests.Response:
        """Выполняет GET-запрос, соблюдая задержку и повторяя его при ошибке."""
        error = None
        for attempt in range(self.retries):
            # Ждём, если после предыдущего запроса прошло меньше delay_seconds.
            pause = self.delay - (time.monotonic() - self.last_request)
            if pause > 0:
                time.sleep(pause)
            try:
                response = self.session.get(url, timeout=self.timeout, **kwargs)
                self.last_request = time.monotonic()

                # 304 — не ошибка: сервер сообщает, что документ не изменился.
                if response.status_code == 304:
                    return response
                response.raise_for_status()
                return response
            except requests.RequestException as exc:
                error = exc
                self.last_request = time.monotonic()
                # Перед следующей попыткой делаем постепенно растущую паузу.
                if attempt + 1 < self.retries:
                    time.sleep(self.delay * (attempt + 1))
        raise RuntimeError(f"не удалось скачать {url}: {error}")


# -----------------------------------------------------------------------------
# 3. Получение списка документов из каждого источника
# -----------------------------------------------------------------------------
def wikipedia_urls(client: HttpClient, source: dict) -> list[str]:
    """Получает URL статей из категорий Википедии через MediaWiki API."""
    api = source.get("api_url", "https://ru.wikipedia.org/w/api.php")
    limit = int(source.get("max_documents", 25))
    result = []
    for category in source["categories"]:
        # API возвращает большие категории частями. continuation указывает,
        # какую часть запросить следующей.
        continuation = {}
        while len(result) < limit:
            params = {
                "action": "query",
                "list": "categorymembers",
                "format": "json",
                "cmtitle": "Категория:" + category,
                "cmnamespace": 0,
                "cmlimit": min(200, limit),
                **continuation,
            }
            data = client.get(api, params=params).json()
            for member in data["query"]["categorymembers"]:
                title = member["title"].replace(" ", "_")
                url = f"https://ru.wikipedia.org/wiki/{quote(title)}"
                if url not in result:
                    result.append(url)
                if len(result) == limit:
                    break
            if len(result) == limit or "continue" not in data:
                break
            continuation = data["continue"]
        if len(result) == limit:
            break
    return result


def wildfauna_urls(client: HttpClient, source: dict) -> list[str]:
    """Обходит страницы рубрики wildfauna.ru и собирает ссылки на статьи."""
    base = source.get("category_url", "https://wildfauna.ru/ryby").rstrip("/")
    limit = int(source.get("max_documents", 25))
    result = []
    page = 1
    while len(result) < limit:
        page_url = base if page == 1 else f"{base}/page/{page}"
        soup = BeautifulSoup(client.get(page_url).text, "lxml")
        found = 0
        # .catItems — HTML-блок со списком материалов рубрики.
        for link in soup.select(".catItems a[href]"):
            url = normalize_url(urljoin(page_url, link["href"]))
            path = urlsplit(url).path.strip("/")
            if urlsplit(url).netloc == urlsplit(base).netloc and path and "/" not in path:
                if url not in result:
                    result.append(url)
                    found += 1
            if len(result) == limit:
                break
        if not found:
            break
        page += 1
    return result


def discover(client: HttpClient, source: dict) -> list[str]:
    """Выбирает способ получения URL по полю type конкретного источника."""
    # Для простого источника URL можно перечислить прямо в YAML.
    if "urls" in source:
        return [normalize_url(url) for url in source["urls"]]
    if source["type"] == "wikipedia":
        return wikipedia_urls(client, source)
    if source["type"] == "wildfauna":
        return wildfauna_urls(client, source)
    raise ValueError(f"неизвестный тип источника: {source['type']}")


def open_database(path: Path) -> sqlite3.Connection:
    """Открывает SQLite и создаёт необходимые таблицы при первом запуске."""
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)

    # Позволяет обращаться к результату запроса как row["url"], а не row[0].
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        -- Скачанные документы. Первые четыре поля требуются заданием.
        CREATE TABLE IF NOT EXISTS documents (
            url TEXT PRIMARY KEY,
            html TEXT NOT NULL,
            source TEXT NOT NULL,
            crawled_at INTEGER NOT NULL,
            -- Остальные поля помогают определять, изменился ли документ.
            checked_at INTEGER NOT NULL,
            content_hash TEXT NOT NULL,
            etag TEXT,
            last_modified TEXT
        );

        -- Постоянная очередь робота. Она сохраняется даже после остановки.
        CREATE TABLE IF NOT EXISTS frontier (
            url TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            last_error TEXT
        );
        """
    )
    # Незавершённый при прошлом выключении URL снова становится первым в очереди.
    db.execute("UPDATE frontier SET status = 'pending' WHERE status IN ('processing', 'failed')")
    db.commit()
    return db


def fill_frontier(db: sqlite3.Connection, client: HttpClient, sources: list[dict]) -> None:
    """При первом запуске получает URL источников и кладёт их в очередь."""
    # Если очередь уже существует, повторное обнаружение URL не требуется.
    if db.execute("SELECT 1 FROM frontier LIMIT 1").fetchone():
        return
    for source in sources:
        # enabled: false позволяет временно выключить проблемный источник.
        if not source.get("enabled", True):
            print(f"[{source['name']}] источник отключён в конфиге")
            continue
        try:
            urls = discover(client, source)
        except Exception as exc:
            # Ошибка одного сайта не должна мешать работе с другими сайтами.
            print(f"[{source['name']}] источник временно недоступен: {exc}")
            continue
        for url in urls:
            # PRIMARY KEY и INSERT OR IGNORE защищают очередь от дубликатов.
            db.execute(
                "INSERT OR IGNORE INTO frontier(url, source) VALUES (?, ?)",
                (normalize_url(url), source["name"]),
            )
        print(f"[{source['name']}] найдено документов: {len(urls)}")
        db.commit()


def fetch_document(db: sqlite3.Connection, client: HttpClient, url: str, source: str) -> str:
    """Скачивает один документ и сохраняет его только при изменении HTML."""
    old = db.execute("SELECT * FROM documents WHERE url = ?", (url,)).fetchone()
    headers = {}
    if old:
        # Условные заголовки позволяют серверу ответить коротким кодом 304,
        # не отправляя весь HTML повторно.
        if old["etag"]:
            headers["If-None-Match"] = old["etag"]
        if old["last_modified"]:
            headers["If-Modified-Since"] = old["last_modified"]

    response = client.get(url, headers=headers)
    # Unix timestamp — количество секунд с 1 января 1970 года.
    now = int(time.time())
    if response.status_code == 304:
        # Обновляем только время проверки, сам документ не перезаписываем.
        db.execute("UPDATE documents SET checked_at = ? WHERE url = ?", (now, url))
        db.commit()
        return "не изменён (HTTP 304)"

    response.encoding = response.encoding or "utf-8"
    html = response.text
    digest = hashlib.sha256(response.content).hexdigest()
    # Некоторые сайты не поддерживают ETag/Last-Modified. Тогда сравниваем
    # контрольную сумму нового HTML с сохранённой контрольной суммой.
    if old and old["content_hash"] == digest:
        db.execute(
            "UPDATE documents SET checked_at = ?, etag = ?, last_modified = ? WHERE url = ?",
            (now, response.headers.get("ETag"), response.headers.get("Last-Modified"), url),
        )
        db.commit()
        return "не изменён (совпала контрольная сумма)"

    # INSERT добавляет новый документ. ON CONFLICT обновляет существующий,
    # но до этого места код доходит только при реальном изменении HTML.
    db.execute(
        """
        INSERT INTO documents(url, html, source, crawled_at, checked_at,
                              content_hash, etag, last_modified)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET
            html=excluded.html, source=excluded.source,
            crawled_at=excluded.crawled_at, checked_at=excluded.checked_at,
            content_hash=excluded.content_hash, etag=excluded.etag,
            last_modified=excluded.last_modified
        """,
        (
            url,
            html,
            source,
            now,
            now,
            digest,
            response.headers.get("ETag"),
            response.headers.get("Last-Modified"),
        ),
    )
    db.commit()
    return "сохранён" if old is None else "обновлён"


def process_initial_queue(db: sqlite3.Connection, client: HttpClient) -> None:
    """Последовательно обрабатывает ещё не скачанные URL из frontier."""
    while True:
        # rowid сохраняет порядок добавления документов в очередь.
        row = db.execute(
            "SELECT url, source FROM frontier WHERE status = 'pending' ORDER BY rowid LIMIT 1"
        ).fetchone()
        if row is None:
            return
        # Статус записывается до сетевого запроса, поэтому видно, какой URL
        # обрабатывался в момент неожиданного завершения программы.
        db.execute("UPDATE frontier SET status = 'processing', last_error = NULL WHERE url = ?", (row["url"],))
        db.commit()
        try:
            result = fetch_document(db, client, row["url"], row["source"])
        except KeyboardInterrupt:
            # Ctrl+C возвращает текущий URL в pending. Он станет первым при
            # следующем запуске — это требование о продолжении работы.
            db.execute("UPDATE frontier SET status = 'pending' WHERE url = ?", (row["url"],))
            db.commit()
            raise
        except Exception as exc:
            # Ошибку сохраняем в базе, но продолжаем обрабатывать другие URL.
            db.execute(
                "UPDATE frontier SET status = 'failed', last_error = ? WHERE url = ?",
                (str(exc), row["url"]),
            )
            db.commit()
            print(f"! {row['url']}: {exc}")
            continue
        db.execute("UPDATE frontier SET status = 'done' WHERE url = ?", (row["url"],))
        db.commit()
        print(f"{result}: {row['url']}")


def recrawl_due(db: sqlite3.Connection, client: HttpClient, interval: int) -> int:
    """Повторно проверяет документы старше заданного интервала."""
    threshold = int(time.time()) - interval
    # checked_at, а не crawled_at, не даёт проверять неизменившуюся страницу
    # снова на каждом проходе.
    rows = db.execute(
        "SELECT url, source FROM documents WHERE checked_at <= ? ORDER BY checked_at", (threshold,)
    ).fetchall()
    for row in rows:
        try:
            result = fetch_document(db, client, row["url"], row["source"])
            print(f"повторная проверка, {result}: {row['url']}")
        except Exception as exc:
            print(f"! повторная проверка {row['url']}: {exc}")
    return len(rows)


def run(config_path: Path) -> None:
    """Загружает YAML и выполняет полный цикл работы робота."""
    # safe_load превращает YAML в обычные словари и списки Python.
    with config_path.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)
    logic = config["logic"]
    database_path = Path(config["db"]["path"])
    # Относительный путь к базе считается от местоположения config.yaml,
    # поэтому запускать программу можно из любого каталога.
    if not database_path.is_absolute():
        database_path = config_path.parent / database_path

    client = HttpClient(logic)
    db = open_database(database_path)
    try:
        # 1) заполняем очередь; 2) скачиваем новые документы;
        # 3) проверяем, не пора ли обновить старые.
        fill_frontier(db, client, config["sources"])
        process_initial_queue(db, client)
        interval = int(logic.get("recrawl_after_seconds", 86400))
        while True:
            checked = recrawl_due(db, client, interval)
            if checked == 0:
                total = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                print(f"Новых документов нет. В базе: {total}. Повторная проверка пока не требуется.")
            if not logic.get("run_forever", False):
                break
            # В постоянном режиме ждём и затем снова ищем просроченные документы.
            time.sleep(float(logic.get("poll_seconds", 60)))
    finally:
        # Соединение закрывается и после успеха, и после любой ошибки.
        db.close()


def main() -> None:
    """Разбирает единственный аргумент командной строки — путь к YAML."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="путь до YAML-конфига")
    args = parser.parse_args()
    try:
        run(args.config.resolve())
    except KeyboardInterrupt:
        print("\nРобот остановлен. При следующем запуске работа продолжится.")


def stop_on_signal(*_args) -> None:
    """Превращает системную команду остановки в обычное безопасное прерывание."""
    raise KeyboardInterrupt


if __name__ == "__main__":
    # SIGTERM используется, например, когда процесс останавливает операционная
    # система или Docker. Обрабатываем его так же безопасно, как Ctrl+C.
    signal.signal(signal.SIGTERM, stop_on_signal)
    main()
