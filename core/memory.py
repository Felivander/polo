"""
Polo — Memory (Phase 5)
Persistent SQLite + ChromaDB Vector Memory.
Learns user patterns and maintains a dynamic profile.
"""

from __future__ import annotations
import sqlite3
import time
import json
import os
from dataclasses import dataclass
from typing import List, Optional

import chromadb
from chromadb.utils import embedding_functions

import config

@dataclass
class ActivityRecord:
    timestamp: float
    app_name: str
    activity: str
    embedding_id: Optional[str] = None


class Memory:
    """
    Hybrid memory: SQLite (history) + ChromaDB (vector retrieval).
    """

    def __init__(self) -> None:
        self.db_path = config.DB_PATH
        self.chroma_path = str(config.CHROMA_PATH)
        
        self._init_db()
        self._init_chroma()
        
        # In-memory cache for the current profile
        self._current_profile: dict = self._load_profile()
        print(f"[Memory] Initialized (Hybrid: SQLite + ChromaDB)")

    # ── Initialization ────────────────────────────────────────────────────────

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL,
                    app_name TEXT,
                    activity TEXT,
                    embedding_id TEXT
                )
            """)
            # Separate table for the learned profile
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS profile (
                    id INTEGER PRIMARY KEY,
                    data TEXT,
                    last_updated REAL
                )
            """)
            conn.commit()

    def _init_chroma(self) -> None:
        """Initialize ChromaDB and its embedding function."""
        self.chroma_client = chromadb.PersistentClient(path=self.chroma_path)
        
        # Use local sentence-transformers (all-MiniLM-L6-v2)
        self.embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=config.EMBED_MODEL
        )
        
        self.collection = self.chroma_client.get_or_create_collection(
            name="activities",
            embedding_function=self.embed_fn
        )

    # ── Write ──────────────────────────────────────────────────────────────────

    def record(self, app_name: str, activity: str) -> None:
        """Save observation to both SQLite and ChromaDB."""
        timestamp = time.time()
        
        # 1. Save to SQLite to get an ID
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO history (timestamp, app_name, activity) VALUES (?, ?, ?)",
                (timestamp, app_name, activity)
            )
            row_id = cursor.lastrowid
            conn.commit()

        # 2. Add to ChromaDB using the row_id as the vector ID
        try:
            vector_id = str(row_id)
            self.collection.add(
                ids=[vector_id],
                documents=[activity],
                metadatas=[{"app": app_name, "time": timestamp}]
            )
        except Exception as e:
            if config.DEV_MODE:
                print(f"[Memory] ChromaDB write error: {e}")

        # 3. Handle housekeeping
        if row_id % 50 == 0:
            self._update_profile()
        
        self._prune_history(row_id)

    def _prune_history(self, current_id: int) -> None:
        """Keep history lean (10k records)."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM history WHERE id < ?", (current_id - 10000,))
            conn.commit()
            # Note: ChromaDB pruning is omitted for now to keep global patterns

    # ── Learning Engine (Profile) ─────────────────────────────────────────────

    def _load_profile(self) -> dict:
        """Load the serialized profile from SQLite."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM profile WHERE id = 1")
            row = cursor.fetchone()
            if row:
                return json.loads(row["data"])
            return {
                "top_apps": [],
                "working_style": "Desconocido",
                "common_patterns": []
            }

    def _update_profile(self) -> None:
        """Extract patterns from recent history and update the vector memory."""
        print("[Memory] Updating user profile logic...")
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT app_name, activity FROM history ORDER BY id DESC LIMIT 100")
            rows = cursor.fetchall()
            
        if not rows: return

        # Simple frequency analysis for top apps
        apps = [r["app_name"] for r in rows]
        top_apps = sorted(set(apps), key=apps.count, reverse=True)[:3]
        
        # Working style heuristic (Phase 5 basic)
        changes = sum(1 for i in range(len(apps)-1) if apps[i] != apps[i+1])
        style = "Multitasking intenso" if changes > 20 else "Foco profundo"

        new_profile = {
            "top_apps": top_apps,
            "working_style": style,
            "observation_count": len(apps),
            "updated_at": time.time()
        }
        
        # Save to DB
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO profile (id, data, last_updated) VALUES (1, ?, ?)",
                (json.dumps(new_profile), time.time())
            )
            conn.commit()
            
        self._current_profile = new_profile

    # ── Read ───────────────────────────────────────────────────────────────────

    def get_context(self) -> dict:
        """Return the complete context for suggestion generation."""
        summary = self.summary()
        return {
            "app_name":          summary["last_app"],
            "activity":          summary["last_activity"],
            "recent_activities": self.recent(10),
            "user_profile":      self._current_profile,
            "similar_past":      self._find_similar(summary["last_activity"])
        }

    def _find_similar(self, current_activity: Optional[str]) -> List[str]:
        """Query ChromaDB for activities similar to the current one."""
        if not current_activity:
            return []
        try:
            results = self.collection.query(
                query_texts=[current_activity],
                n_results=3
            )
            # return the documents (strings) found
            return results.get("documents", [[]])[0]
        except Exception:
            return []

    def recent(self, n: int = 20) -> List[ActivityRecord]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT timestamp, app_name, activity, embedding_id FROM history ORDER BY id DESC LIMIT ?",
                (n,)
            )
            rows = cursor.fetchall()
            return [
                ActivityRecord(
                    timestamp=r["timestamp"],
                    app_name=r["app_name"],
                    activity=r["activity"],
                    embedding_id=r["embedding_id"]
                ) for r in rows
            ][::-1]

    def summary(self) -> dict:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as total FROM history")
            total = cursor.fetchone()["total"]
            cursor.execute("SELECT app_name, activity FROM history ORDER BY id DESC LIMIT 1")
            last = cursor.fetchone()
            
            if not last:
                return {"total": total, "last_app": "Nada", "last_activity": "Esperando..."}
                
            return {
                "total": total,
                "last_app": last["app_name"],
                "last_activity": last["activity"],
            }
