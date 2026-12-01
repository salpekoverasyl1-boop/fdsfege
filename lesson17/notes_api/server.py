"""REST API для заметок. Запуск: py -m notes_api.server [порт] [файл]

GET    /notes          список заметок
GET    /notes/{id}     одна заметка
POST   /notes          создать: {"title": str, "text": str (необязательно)}
PUT    /notes/{id}     изменить: {"title"?: str, "text"?: str}
DELETE /notes/{id}     удалить
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .storage import NoteStore, StorageError

MAX_BODY = 1_000_000   # байт
MAX_DRAIN = 16_000_000 # тело до этого размера дочитываем перед ответом 413
MAX_TITLE = 200        # символов


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def validate(data, partial):
    """Проверяет тело запроса. partial=True для PUT (все поля необязательны)."""
    if not isinstance(data, dict):
        raise ApiError(400, "body must be a JSON object")
    unknown = set(data) - {"title", "text"}
    if unknown:
        raise ApiError(400, f"unknown fields: {', '.join(sorted(unknown))}")
    if not partial and "title" not in data:
        raise ApiError(400, "title is required")
    if "title" in data:
        title = data["title"]
        if not isinstance(title, str) or not title.strip():
            raise ApiError(400, "title must be a non-empty string")
        if len(title) > MAX_TITLE:
            raise ApiError(400, f"title is longer than {MAX_TITLE} characters")
    if "text" in data and not isinstance(data["text"], str):
        raise ApiError(400, "text must be a string")
    if partial and not data:
        raise ApiError(400, "nothing to update")
    return data


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload=None):
            body = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            if payload is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _route(self):
            """Возвращает (коллекция?, id). Query string игнорируется."""
            parts = urlsplit(self.path).path.strip("/").split("/")
            if parts == ["notes"]:
                return True, None
            if len(parts) == 2 and parts[0] == "notes" and parts[1].isdigit():
                return False, int(parts[1])
            raise ApiError(404, "not found")

        def _read_json(self):
            raw_len = self.headers.get("Content-Length")
            if raw_len is None or not raw_len.isdigit() or int(raw_len) == 0:
                raise ApiError(400, "request body is required")
            length = int(raw_len)
            if length > MAX_BODY:
                # Если ответить, не дочитав тело, и закрыть сокет, клиент, который ещё
                # отправляет данные, получает "connection reset" вместо 413.
                # Поэтому умеренно большое тело дочитываем (кусками, без хранения).
                if length <= MAX_DRAIN:
                    remaining = length
                    while remaining > 0:
                        chunk = self.rfile.read(min(65536, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                self.close_connection = True
                raise ApiError(413, f"body is larger than {MAX_BODY} bytes")
            try:
                return json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                raise ApiError(400, "invalid JSON")

        def _handle(self, action):
            try:
                action()
            except ApiError as e:
                self._send(e.status, {"error": e.message})
            except StorageError:
                self.log_error("storage error: %s", sys.exc_info()[1])
                self._send(500, {"error": "storage is unavailable"})
            except Exception:
                self.log_error("unexpected error: %s", sys.exc_info()[1])
                self._send(500, {"error": "internal server error"})

        def _get(self):
            is_collection, note_id = self._route()
            if is_collection:
                return self._send(200, store.list())
            note = store.get(note_id)
            if note is None:
                raise ApiError(404, "not found")
            self._send(200, note)

        def _post(self):
            is_collection, _ = self._route()
            if not is_collection:
                raise ApiError(405, "use POST /notes")
            data = validate(self._read_json(), partial=False)
            self._send(201, store.create(data["title"].strip(), data.get("text", "")))

        def _put(self):
            is_collection, note_id = self._route()
            if is_collection:
                raise ApiError(405, "use PUT /notes/{id}")
            data = validate(self._read_json(), partial=True)
            title = data["title"].strip() if "title" in data else None
            note = store.update(note_id, title, data.get("text"))
            if note is None:
                raise ApiError(404, "not found")
            self._send(200, note)

        def _delete(self):
            is_collection, note_id = self._route()
            if is_collection:
                raise ApiError(405, "use DELETE /notes/{id}")
            if not store.delete(note_id):
                raise ApiError(404, "not found")
            self._send(204)

        def do_GET(self):
            self._handle(self._get)

        def do_POST(self):
            self._handle(self._post)

        def do_PUT(self):
            self._handle(self._put)

        def do_DELETE(self):
            self._handle(self._delete)

        def log_message(self, *args):
            pass

    return Handler


def run(port=8000, path="notes.json"):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(NoteStore(path)))
    print(f"Notes API: http://127.0.0.1:{port}/notes  (файл: {path})")
    server.serve_forever()


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 8000, sys.argv[2] if len(sys.argv) > 2 else "notes.json")
