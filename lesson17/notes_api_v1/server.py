"""REST API для заметок. Запуск: py -m notes_api.server [порт] [файл]"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .storage import NoteStore


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload=None):
            body = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            length = int(self.headers.get("Content-Length", 0))
            return json.loads(self.rfile.read(length))

        def _note_id(self):
            parts = self.path.strip("/").split("/")
            if len(parts) == 2 and parts[0] == "notes":
                return int(parts[1])
            return None

        def do_GET(self):
            if self.path == "/notes":
                return self._send(200, store.list())
            note_id = self._note_id()
            note = store.get(note_id)
            if note is None:
                return self._send(404, {"error": "not found"})
            self._send(200, note)

        def do_POST(self):
            if self.path != "/notes":
                return self._send(404, {"error": "not found"})
            data = self._read_json()
            if "title" not in data:
                return self._send(400, {"error": "title is required"})
            note = store.create(data["title"], data.get("text", ""))
            self._send(201, note)

        def do_PUT(self):
            note_id = self._note_id()
            data = self._read_json()
            note = store.update(note_id, data.get("title"), data.get("text"))
            if note is None:
                return self._send(404, {"error": "not found"})
            self._send(200, note)

        def do_DELETE(self):
            if store.delete(self._note_id()):
                return self._send(204)
            self._send(404, {"error": "not found"})

        def log_message(self, *args):
            pass

    return Handler


def run(port=8000, path="notes.json"):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(NoteStore(path)))
    print(f"Notes API: http://127.0.0.1:{port}/notes  (файл: {path})")
    server.serve_forever()


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 8000, sys.argv[2] if len(sys.argv) > 2 else "notes.json")
