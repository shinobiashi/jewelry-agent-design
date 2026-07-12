import json
import threading
from pathlib import Path

STORE_PATH = Path(__file__).resolve().parent / "data" / "gift_sessions.json"

_lock = threading.Lock()
_cache: dict[str, dict] | None = None


def configure(path: Path) -> None:
    """Point the store at a different file and drop the in-memory cache.

    Used by tests to isolate runs from the real gift_sessions.json.
    """
    global STORE_PATH, _cache
    STORE_PATH = path
    _cache = None


def _load() -> dict[str, dict]:
    global _cache
    if _cache is not None:
        return _cache
    if STORE_PATH.exists():
        records = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        _cache = {record["gift_id"]: record for record in records}
    else:
        _cache = {}
    return _cache


def _persist() -> None:
    STORE_PATH.write_text(
        json.dumps(list(_cache.values()), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_gift_page(record: dict) -> None:
    with _lock:
        store = _load()
        store[record["gift_id"]] = record
        _persist()


def get_gift_page(gift_id: str) -> dict | None:
    with _lock:
        return _load().get(gift_id)


def add_reaction(gift_id: str, reaction: dict) -> dict | None:
    with _lock:
        store = _load()
        record = store.get(gift_id)
        if record is None:
            return None
        record.setdefault("reactions", []).append(reaction)
        _persist()
        return record
