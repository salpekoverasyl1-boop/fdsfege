"""Запуск: py tests/run_tests.py notes_api_v1   или   py tests/run_tests.py notes_api"""
import http.client
import importlib
import json
import os
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
pkg = sys.argv[1] if len(sys.argv) > 1 else "notes_api"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
server_mod = importlib.import_module(f"{pkg}.server")
storage_mod = importlib.import_module(f"{pkg}.storage")


class Api:
    """Поднимает сервер на свободном порту с отдельным файлом заметок."""

    def __init__(self, path=None):
        self.path = path or os.path.join(tempfile.mkdtemp(), "notes.json")
        handler = server_mod.make_handler(storage_mod.NoteStore(self.path))
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]

    def req(self, method, url, body=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        try:
            c.request(method, url, body=data)
            r = c.getresponse()
            text = r.read().decode()
            return r.status, (json.loads(text) if text else None)
        except Exception as e:
            return "обрыв соединения", type(e).__name__
        finally:
            c.close()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def field(n, key):
    return n.get(key) if isinstance(n, dict) else n


def t_create():
    a = Api(); s, n = a.req("POST", "/notes", {"title": "Купить", "text": "молоко"}); a.close()
    return s == 201 and field(n, "id") == 1, f"{s}, id={field(n, 'id')}"


def t_list():
    a = Api(); a.req("POST", "/notes", {"title": "a"}); a.req("POST", "/notes", {"title": "b"})
    s, n = a.req("GET", "/notes"); a.close()
    return s == 200 and len(n) == 2, f"{s}, заметок: {len(n) if isinstance(n, list) else n}"


def t_get_one():
    a = Api(); a.req("POST", "/notes", {"title": "a"}); s, n = a.req("GET", "/notes/1"); a.close()
    return s == 200 and field(n, "title") == "a", f"{s}, title={field(n, 'title')}"


def t_update():
    a = Api(); a.req("POST", "/notes", {"title": "a", "text": "x"})
    s, n = a.req("PUT", "/notes/1", {"text": "y"}); a.close()
    return s == 200 and field(n, "text") == "y" and field(n, "title") == "a", f"{s}, text={field(n, 'text')}"


def t_delete():
    a = Api(); a.req("POST", "/notes", {"title": "a"})
    s1, _ = a.req("DELETE", "/notes/1"); s2, _ = a.req("GET", "/notes/1"); a.close()
    return (s1, s2) == (204, 404), f"DELETE {s1}, затем GET {s2}"


def t_persist():
    a = Api(); a.req("POST", "/notes", {"title": "Привет, мир"}); a.close()
    b = Api(a.path); s, n = b.req("GET", "/notes/1"); b.close()
    return s == 200 and field(n, "title") == "Привет, мир", f"{s}, title={field(n, 'title')}"


def t_not_found():
    a = Api()
    r = [a.req("GET", "/notes/99")[0], a.req("PUT", "/notes/99", {"title": "x"})[0], a.req("DELETE", "/notes/99")[0]]
    a.close()
    return r == [404, 404, 404], " / ".join(map(str, r))


def t_id_after_delete():
    a = Api()
    for t in "abc":
        a.req("POST", "/notes", {"title": t})
    a.req("DELETE", "/notes/1")
    a.req("POST", "/notes", {"title": "d"})
    _, all_ = a.req("GET", "/notes"); a.close()
    ids = [x["id"] for x in all_]
    return len(ids) == len(set(ids)), f"id заметок: {ids}"


def t_clear_text():
    a = Api(); a.req("POST", "/notes", {"title": "a", "text": "x"})
    s, n = a.req("PUT", "/notes/1", {"text": ""}); a.close()
    return s == 200 and field(n, "text") == "", f"{s}, text={field(n, 'text')!r}"


def t_bad_id():
    a = Api(); s, n = a.req("GET", "/notes/abc"); a.close()
    return s == 404, f"{s}" if s == 404 else f"{s} ({n})"


def t_bad_json():
    a = Api(); s, n = a.req("POST", "/notes", raw=b"{title: oops"); a.close()
    return s == 400, f"{s}" if s == 400 else f"{s} ({n})"


def t_json_string():
    a = Api(); s, n = a.req("POST", "/notes", raw=b'"my title"'); a.close()
    return s == 400, f"{s}" if s == 400 else f"{s} ({n})"


def t_bad_title():
    a = Api()
    r = [a.req("POST", "/notes", {"title": ""})[0],
         a.req("POST", "/notes", {"title": 123})[0],
         a.req("POST", "/notes", {"title": "a", "text": ["x"]})[0]]
    a.close()
    return r == [400, 400, 400], " / ".join(map(str, r))


def t_no_body():
    a = Api(); s, n = a.req("POST", "/notes"); a.close()
    return s == 400, f"{s}" if s == 400 else f"{s} ({n})"


def t_too_big():
    a = Api(); s, n = a.req("POST", "/notes", {"title": "a", "text": "x" * 2_000_000}); a.close()
    return s == 413, f"{s}"


def t_query_string():
    a = Api(); a.req("POST", "/notes", {"title": "a"}); s, n = a.req("GET", "/notes?limit=10"); a.close()
    return s == 200, f"{s}"


def t_corrupted_file():
    path = os.path.join(tempfile.mkdtemp(), "notes.json")
    Path(path).write_text("{broken", encoding="utf-8")
    a = Api(path); s, n = a.req("GET", "/notes"); a.close()
    return s == 500 and isinstance(n, dict) and "error" in n, f"{s} ({n})"


def t_concurrent():
    a = Api()
    threads = [threading.Thread(target=a.req, args=("POST", "/notes", {"title": f"n{i}"})) for i in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    s, all_ = a.req("GET", "/notes"); a.close()
    if not isinstance(all_, list):
        return False, f"GET /notes: {s} ({all_})"
    ids = [x["id"] for x in all_]
    return len(ids) == 50 and len(set(ids)) == 50, f"сохранено {len(ids)} из 50, уникальных id: {len(set(ids))}"


CASES = [
    ("T1", "обычный", "POST /notes {title, text}", "201, id=1", t_create),
    ("T2", "обычный", "GET /notes после 2 созданий", "200, 2 заметки", t_list),
    ("T3", "обычный", "GET /notes/1", "200, заметка", t_get_one),
    ("T4", "обычный", "PUT /notes/1 {text: 'y'}", "200, text изменён", t_update),
    ("T5", "обычный", "DELETE /notes/1, затем GET", "204, затем 404", t_delete),
    ("T6", "обычный", "перезапуск сервера с тем же файлом, кириллица", "заметка на месте", t_persist),
    ("T7", "граничный", "GET / PUT / DELETE /notes/99", "404 / 404 / 404", t_not_found),
    ("T8", "граничный", "создать 3, удалить №1, создать ещё", "все id уникальны", t_id_after_delete),
    ("T9", "граничный", "PUT {text: ''}: очистить текст", "200, text = ''", t_clear_text),
    ("T10", "вредоносный", "GET /notes/abc", "404", t_bad_id),
    ("T11", "вредоносный", "POST с битым JSON", "400", t_bad_json),
    ("T12", "вредоносный", "POST с телом \"my title\" (строка, не объект)", "400", t_json_string),
    ("T13", "вредоносный", "title пустой / число / text-список", "400 / 400 / 400", t_bad_title),
    ("T14", "граничный", "POST без тела", "400", t_no_body),
    ("T15", "вредоносный", "POST с текстом 2 МБ", "413", t_too_big),
    ("T16", "граничный", "GET /notes?limit=10", "200", t_query_string),
    ("T17", "граничный", "файл notes.json повреждён", "500 с JSON-ошибкой", t_corrupted_file),
    ("T18", "граничный", "50 одновременных POST", "50 заметок, 50 уникальных id", t_concurrent),
]

if __name__ == "__main__":
    failed = 0
    print(f"### Пакет: {pkg}\n")
    print("| # | Тип | Сценарий | Ожидаемый | Фактический | Итог |")
    print("|---|---|---|---|---|---|")
    for cid, kind, desc, exp, fn in CASES:
        try:
            ok, actual = fn()
        except Exception as e:
            ok, actual = False, f"тест упал: {type(e).__name__}: {e}"
        failed += not ok
        print(f"| {cid} | {kind} | {desc} | {exp} | {actual} | {'PASS' if ok else '**FAIL**'} |")
    print(f"\nПровалено: {failed} из {len(CASES)}")
    sys.exit(1 if failed else 0)
