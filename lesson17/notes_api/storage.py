import json
import os
import threading
from datetime import datetime, timezone


class StorageError(Exception):
    """Файл заметок повреждён или не читается."""


class NoteStore:
    """Хранилище заметок в JSON-файле.

    Формат файла: {"next_id": N, "notes": [...]}.
    - next_id хранится отдельно, поэтому id не переиспользуются после удаления;
    - все операции идут под одной блокировкой (сервер многопоточный);
    - запись атомарная: временный файл + os.replace, файл не останется недописанным.
    """

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()

    def _load(self):
        if not os.path.exists(self.path):
            return {"next_id": 1, "notes": []}
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            raise StorageError(f"cannot read {self.path}: {e}") from e
        if isinstance(data, list):  # старый формат: просто список заметок
            data = {"next_id": max((n["id"] for n in data), default=0) + 1, "notes": data}
        if not isinstance(data, dict) or not isinstance(data.get("notes"), list):
            raise StorageError(f"unexpected format in {self.path}")
        return data

    def _save(self, data):
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def list(self):
        with self._lock:
            return self._load()["notes"]

    def get(self, note_id):
        with self._lock:
            return next((n for n in self._load()["notes"] if n["id"] == note_id), None)

    def create(self, title, text):
        with self._lock:
            data = self._load()
            note = {
                "id": data["next_id"],
                "title": title,
                "text": text,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            data["notes"].append(note)
            data["next_id"] += 1
            self._save(data)
            return note

    def update(self, note_id, title=None, text=None):
        with self._lock:
            data = self._load()
            for note in data["notes"]:
                if note["id"] == note_id:
                    # `is not None`, а не `if text:` — иначе пустую строку нельзя записать
                    if title is not None:
                        note["title"] = title
                    if text is not None:
                        note["text"] = text
                    self._save(data)
                    return note
            return None

    def delete(self, note_id):
        with self._lock:
            data = self._load()
            remaining = [n for n in data["notes"] if n["id"] != note_id]
            if len(remaining) == len(data["notes"]):
                return False
            data["notes"] = remaining
            self._save(data)
            return True
