"""Configuration lue dans les variables d'environnement (fichier .env en local, voir .env.example)."""

import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def _env(nom: str, defaut: str = "") -> str:
    return os.environ.get(nom, defaut).strip()


def charger_dotenv(fichier: Path = RACINE / ".env") -> None:
    """Lecture minimale d'un fichier .env (clé=valeur), sans dépendance externe."""
    if not fichier.exists():
        return
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if ligne and not ligne.startswith("#") and "=" in ligne:
            cle, val = ligne.split("=", 1)
            os.environ.setdefault(cle.strip(), val.strip().strip('"').strip("'"))


charger_dotenv()

ANTHROPIC_API_KEY = _env("ANTHROPIC_API_KEY")
# Modèle léger pour le dialogue, modèle plus fort pour les tâches complexes (voir app/agent.py : choisir_modele)
MODELE_LEGER = _env("MODELE_LEGER", "claude-haiku-5-5")
MODELE_FORT = _env("MODELE_FORT", "claude-sonnet-5-5")
# "auto" : Claude si une clé est fournie, sinon agent de démonstration à règles ; "demo" force la démo
MODE = _env("PALUCONNECT_MODE", "auto")
MAX_ETAPES = int(_env("MAX_ETAPES", "8"))  # nombre maximal d'appels d'outils par réponse

FICHIER_GRAPHE = Path(_env("FICHIER_GRAPHE", str(RACINE / "data" / "graph.json")))
DOSSIER_RESULTATS = Path(_env("DOSSIER_RESULTATS", str(RACINE / "data" / "resultats")))
FICHIER_APPELS = Path(_env("FICHIER_APPELS", str(RACINE / "data" / "appels_financement.json")))
BASE_SQLITE = Path(_env("BASE_SQLITE", str(RACINE / "var" / "paluconnect.db")))
JOURNAL = Path(_env("JOURNAL", str(RACINE / "var" / "journal.jsonl")))

# WhatsApp Business (Meta Cloud API) — optionnel
WHATSAPP_TOKEN = _env("WHATSAPP_TOKEN")
WHATSAPP_PHONE_ID = _env("WHATSAPP_PHONE_ID")
WHATSAPP_VERIFY_TOKEN = _env("WHATSAPP_VERIFY_TOKEN")
