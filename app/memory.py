"""Mémoire : historique des conversations par session (SQLite), pour donner le contexte au modèle."""

import sqlite3
import time
from pathlib import Path

from . import config


class Memoire:
    def __init__(self, chemin: Path = config.BASE_SQLITE):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(chemin, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS messages (session TEXT, role TEXT, contenu TEXT, ts REAL)")
        self.db.commit()

    def ajouter(self, session: str, role: str, contenu: str) -> None:
        self.db.execute("INSERT INTO messages VALUES (?, ?, ?, ?)", (session, role, contenu, time.time()))
        self.db.commit()

    def historique(self, session: str, limite: int = 10) -> list[dict]:
        lignes = self.db.execute("SELECT role, contenu FROM messages WHERE session = ? ORDER BY ts DESC LIMIT ?",
                                 (session, limite)).fetchall()
        hist = [{"role": r, "content": c} for r, c in reversed(lignes)]
        while hist and hist[0]["role"] != "user":  # l'API attend un premier message utilisateur
            hist.pop(0)
        return hist
