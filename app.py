"""Курсовое задание: веб-приложение MarketPlace с приёмом GET и POST.

GET:
    /                  — главная страница;
    /contacts.html     — страница «Контакты»;
    /index.html и др.  — остальные страницы макета;
    /css/...           — стили страниц;
    неизвестный адрес  — снова страница «Контакты».

POST — данные формы читаются из тела запроса, печатаются в консоль,
       в ответ отправляется страница-подтверждение.

Запуск:
    python app.py

После запуска откройте http://127.0.0.1:8000/ (контакты) или, например,
http://127.0.0.1:8000/index.html — остальные страницы макета.
"""

from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HOST = "127.0.0.1"
PORT = 8000

BASE_DIR = Path(__file__).resolve().parent
INDEX_FILE = BASE_DIR / "home" / "templates" / "home" / "index.html"
CONTACTS_FILE = BASE_DIR / "contacts" / "templates" / "contacts" / "contacts.html"

# Маршруты страниц. Именно этот словарь и есть «маршрутизация»:
# по адресу из строки браузера выбирается конкретный файл.
PAGES = {
    "/": INDEX_FILE,
    "/index.html": INDEX_FILE,
    "/contacts.html": CONTACTS_FILE,
    "/catalog.html": BASE_DIR / "catalog" / "templates" / "catalog" / "catalog.html",
    "/favorites.html": BASE_DIR / "favorites" / "templates" / "favorites" / "favorites.html",
    "/orders.html": BASE_DIR / "orders" / "templates" / "orders" / "orders.html",
    "/profile.html": BASE_DIR / "user_profile" / "templates" / "user_profile" / "profile.html",
    "/seller.html": BASE_DIR / "seller" / "templates" / "seller" / "seller.html",
}

# Типы файлов, которые сервер умеет отдавать.
MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".ico": "image/x-icon",
}

# Русские подписи для полей формы (в консоли печатаются исходные имена полей).
FIELD_LABELS = {
    "name": "Имя",
    "email": "Почта",
    "message": "Сообщение",
}

RESULT_PAGE = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Сообщение получено — MarketPlace</title>
  <link href="https://cdn.jsdelivr.net/gh/Master2077/marketplace@main/css/common.css" rel="stylesheet">
  <style>
    body {
      margin: 0;
      background: #121212;
      color: #f5f5f5;
      font-family: Arial, sans-serif;
    }

    .result {
      max-width: 620px;
      margin: 70px auto;
      padding: 26px;
      border: 1px solid #2b2b2b;
      border-radius: 16px;
      background: #181818;
    }

    .result h1 {
      margin: 0 0 8px;
      font-size: 24px;
    }

    .result p {
      margin: 0 0 18px;
      color: #a7a7a7;
      font-size: 14px;
    }

    .result dl {
      display: grid;
      grid-template-columns: 150px 1fr;
      gap: 8px 16px;
      margin: 0 0 22px;
    }

    .result dt {
      color: #a7a7a7;
      font-size: 13px;
    }

    .result dd {
      margin: 0;
      font-size: 14px;
      overflow-wrap: anywhere;
    }

    .result a {
      color: #e53935;
      font-size: 14px;
      text-decoration: none;
    }

    .result a:hover {
      text-decoration: underline;
    }
  </style>
</head>
<body>
  <main class="result">
    <h1>Сообщение получено</h1>
    <p>Данные отправлены на сервер и выведены в консоли.</p>
    <dl>{rows}</dl>
    <a href="/contacts.html">← Вернуться на страницу «Контакты»</a>
  </main>
</body>
</html>
"""


class MarketplaceHandler(BaseHTTPRequestHandler):
    """GET раздаёт страницы по маршрутам, POST печатает данные формы."""

    def do_GET(self):
        """Отдаёт найденную страницу или статический файл вместе с заголовками."""
        body, content_type = self.build_response(self.path)
        self.send_body(body, content_type)

    def do_HEAD(self):
        """Отправляет заголовки того же ресурса без тела ответа."""
        body, content_type = self.build_response(self.path)

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

    def build_response(self, raw_path):
        """Возвращает (тело ответа, Content-Type) для запрошенного адреса."""
        file_path = self.resolve_file(raw_path)
        suffix = file_path.suffix.lower()

        if suffix == ".html":
            # HTML читаем через with open(), как требует задание.
            with open(file_path, "r", encoding="utf-8") as file:
                return file.read().encode("utf-8"), "text/html; charset=utf-8"

        with open(file_path, "rb") as file:
            return file.read(), MIME_TYPES.get(suffix, "application/octet-stream")

    def resolve_file(self, raw_path):
        """Превращает адрес из браузера в путь к файлу на диске."""
        path = urlsplit(raw_path).path

        # Известные страницы — по словарю маршрутов.
        if path in PAGES:
            return PAGES[path]

        # Остальные файлы (css, картинки) — если лежат внутри папки проекта.
        candidate = (BASE_DIR / path.lstrip("/")).resolve()
        if candidate.is_file() and candidate.is_relative_to(BASE_DIR) and candidate.suffix.lower() in MIME_TYPES:
            return candidate

        # Неизвестный адрес — страница «Контакты» (условие задания).
        return CONTACTS_FILE

    def send_body(self, body, content_type):
        """Отправляет успешный HTTP-ответ с типом содержимого, размером и телом."""
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # 1. Читаем тело запроса: длина указана в заголовке Content-Length.
        """Печатает полученные поля и возвращает HTML-подтверждение с экранированными значениями."""
        length = int(self.headers.get("Content-Length") or 0)
        raw_body = self.rfile.read(length)

        # 2. Декодируем с учётом кодировки из заголовка Content-Type.
        content_type = self.headers.get("Content-Type", "")
        charset = "utf-8"
        if "charset=" in content_type:
            charset = content_type.split("charset=")[-1].strip()
        body = raw_body.decode(charset, errors="replace")

        # 3. Печатаем в консоль всё, что пришло от пользователя.
        print("\n" + "=" * 60)
        print(f"POST {self.path}")
        print(f"Content-Type: {content_type}")
        print(f"Content-Length: {length}")
        print("-" * 60)

        fields = []
        parsed = parse_qs(body, keep_blank_values=True)
        if parsed:
            for key, values in parsed.items():
                for value in values:
                    fields.append((key, value))
                    print(f"{key}: {value}")
        else:
            fields.append(("тело запроса", body))
            print(body)

        print("-" * 60)
        print(f"Сырое тело запроса: {body}")
        print("=" * 60)

        # 4. Отправляем страницу-подтверждение с принятыми данными.
        #    Значения экранируются: пользовательский текст не может
        #    превратиться в HTML-тег или скрипт.
        rows = "".join(
            f"<dt>{escape(FIELD_LABELS.get(key, key))}</dt><dd>{escape(value)}</dd>" for key, value in fields
        )
        self.send_body(
            RESULT_PAGE.replace("{rows}", rows).encode("utf-8"),
            "text/html; charset=utf-8",
        )

    def log_message(self, fmt, *args):
        # Аккуратный лог запросов в консоли.
        """Выводит адрес клиента и сообщение HTTP-сервера в консоль."""
        print(f"{self.address_string()} — {fmt % args}")


def main():
    """Запускает старый учебный HTTP-сервер и закрывает его при остановке с клавиатуры."""
    server = HTTPServer((HOST, PORT), MarketplaceHandler)

    print(f"Сервер запущен: http://{HOST}:{PORT}/")
    print("  /                — главная")
    print("  /contacts.html   — «Контакты»")
    print("  /index.html      — главная")
    print("  /catalog.html    — каталог")
    print("  /favorites.html  — избранное")
    print("  /orders.html     — заказы")
    print("  /profile.html    — профиль")
    print("  /seller.html     — страница автора")
    print("Неизвестный адрес — тоже «Контакты». POST печатает данные в консоли.")
    print("Ctrl+C — остановить.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
