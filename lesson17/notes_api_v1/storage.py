import json
import os
from datetime import datetime, timezone


class NoteStore:
    """Хранилище заметок в JSON-файле."""

    def __init__(self, path):
        self.path = path

    def _load(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def _save(self, notes):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(notes, f, ensure_ascii=False, indent=2)

    def list(self):
        return self._load()

    def get(self, note_id):
        for note in self._load():
            if note["id"] == note_id:
                return note
        return None

    def create(self, title, text):
        notes = self._load()
        note = {
            "id": len(notes) + 1,
            "title": title,
            "text": text,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        notes.append(note)
        self._save(notes)
        return note

    def update(self, note_id, title=None, text=None):
        notes = self._load()
        for note in notes:
            if note["id"] == note_id:
                if title:
                    note["title"] = title
                if text:
                    note["text"] = text
                self._save(notes)
                return note
        return None

    def delete(self, note_id):
        notes = self._load()
        new_notes = [n for n in notes if n["id"] != note_id]
        if len(new_notes) == len(notes):
            return False
        self._save(new_notes)
        return True
