"""SQLite cache to avoid re-processing the same articles."""
import sqlite3
import json
import hashlib
from typing import Optional, Dict, Any
from config import Config

def _hash_key(url: str, published_at: str) -> str:
    raw = f"{url}|{published_at}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

class Cache:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or Config.CACHE_DB_PATH
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_articles (
                    cache_key TEXT PRIMARY KEY,
                    url TEXT,
                    published_at TEXT,
                    payload_json TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def get(self, url: str, published_at: str) -> Optional[Dict[str, Any]]:
        if not Config.CACHE_ENABLED:
            return None
        key = _hash_key(url, published_at)
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT payload_json FROM processed_articles WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if not row:
            return None
        return json.loads(row[0])

    def set(self, url: str, published_at: str, payload: Dict[str, Any]) -> None:
        if not Config.CACHE_ENABLED:
            return
        key = _hash_key(url, published_at)
        payload_json = json.dumps(payload, ensure_ascii=False)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO processed_articles(cache_key, url, published_at, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (key, url, published_at, payload_json),
            )
            conn.commit()
