"""Garde-fous appliqués par le Harness, indépendamment du modèle :
1. tout DOI cité dans une réponse doit appartenir au corpus, sinon un avertissement est ajouté ;
2. chaque appel d'outil est journalisé (var/journal.jsonl) ;
3. l'agent n'envoie jamais de message : un brouillon est toujours marqué « à valider »."""

import json
import re
import time
from pathlib import Path

from . import config
from .tools import Reseau, normaliser

MOTIF_DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>)\]]+", re.I)


def verifier_dois(texte: str, reseau: Reseau) -> list[str]:
    """Renvoie les DOI cités dans le texte qui ne figurent pas dans le corpus."""
    return [d for d in MOTIF_DOI.findall(texte) if normaliser(d.rstrip(".,;")) not in reseau.dois]


def appliquer(texte: str, reseau: Reseau) -> tuple[str, list[str]]:
    inconnus = verifier_dois(texte, reseau)
    if inconnus:
        texte += "\n\n⚠ Garde-fou : DOI non trouvé(s) dans le corpus, à vérifier : " + ", ".join(inconnus)
    if re.search(r"objet\s*:", texte, re.I) and "valider" not in normaliser(texte):
        texte = "**Brouillon — à relire et valider, rien n'est envoyé.**\n\n" + texte
    return texte, inconnus


def journaliser(session: str, trace: list[dict], fichier: Path = config.JOURNAL) -> None:
    fichier.parent.mkdir(parents=True, exist_ok=True)
    with fichier.open("a", encoding="utf-8") as f:
        for t in trace:
            f.write(json.dumps({"ts": time.time(), "session": session, **t}, ensure_ascii=False) + "\n")
