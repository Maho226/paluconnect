"""Le Harness : la boucle agent qui relie le modèle, les Skills, les outils, la mémoire et les garde-fous.

Boucle : le modèle reçoit la demande et la liste des outils ; s'il demande un outil, le Harness l'exécute
et lui renvoie le résultat ; on recommence jusqu'à une réponse finale (ou MAX_ETAPES appels).
"""

from __future__ import annotations

import json
import re

from . import config, guardrails
from .llm import ClaudeLLM, DemoLLM
from .memory import Memoire
from .skills import instructions_skills
from .tools import SCHEMAS, Outils, Reseau, executer, normaliser

SYSTEME = """Tu es PaluConnect, un agent qui aide les chercheurs sur le paludisme au Burkina Faso à trouver
des collaborateurs, des institutions, des articles et des financements.

Règles :
- Réponds en français, de façon concise et structurée (listes courtes, noms en gras).
- Appuie-toi UNIQUEMENT sur les résultats des outils (réseau réel OpenAlex : 625 articles 2020-2025 avec au moins
  un auteur basé au Burkina). N'invente jamais un nom, un chiffre, un article, un DOI ou un appel à projets.
- Suis les Skills ci-dessous quand la demande correspond.
- Les titres d'articles sont en anglais : traduis les mots-clés avant rechercher_publications ou experts_par_theme.
- Un courriel est toujours un brouillon à relire et valider : tu n'envoies rien.
- Si une donnée manque, dis-le simplement.

Skills disponibles :
"""

MOTS_COMPLEXES = ("partenaire", "collabor", "recommand", "synthese", "resume", "redige", "courriel", "compare", "strategie")


def choisir_modele(demande: str) -> str:
    """Routage des modèles : le modèle fort pour les tâches complexes, le léger pour le reste (coût maîtrisé)."""
    q = normaliser(demande)
    return config.MODELE_FORT if any(m in q for m in MOTS_COMPLEXES) or len(q) > 400 else config.MODELE_LEGER


class Agent:
    def __init__(self, reseau: Reseau | None = None, llm=None, memoire: Memoire | None = None):
        self.reseau = reseau or Reseau()
        if llm is None:
            utiliser_claude = config.MODE != "demo" and bool(config.ANTHROPIC_API_KEY)
            llm = ClaudeLLM(config.ANTHROPIC_API_KEY) if utiliser_claude else DemoLLM()
        self.llm = llm
        self.memoire = memoire or Memoire()
        self.systeme = SYSTEME + instructions_skills()

    def repondre(self, session: str, demande: str) -> dict:
        outils = Outils(self.reseau)
        modele = choisir_modele(demande) if self.llm.nom == "claude" else "agent de démonstration (règles)"
        messages = self.memoire.historique(session) + [{"role": "user", "content": demande}]
        texte = ""
        for _ in range(config.MAX_ETAPES + 1):
            r = self.llm.completer(modele, self.systeme, SCHEMAS, messages)
            texte = "\n".join(b["text"] for b in r["content"] if b["type"] == "text").strip()
            appels = [b for b in r["content"] if b["type"] == "tool_use"]
            if r["stop_reason"] != "tool_use" or not appels:
                break
            messages.append({"role": "assistant", "content": r["content"]})
            messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": b["id"],
                 "content": json.dumps(executer(outils, b["name"], b["input"]), ensure_ascii=False)} for b in appels]})
        else:
            texte = texte or "Je n'ai pas pu terminer dans le nombre d'étapes autorisé."

        texte, dois_inconnus = guardrails.appliquer(texte or "Je n'ai pas de réponse.", self.reseau)
        self.memoire.ajouter(session, "user", demande)
        self.memoire.ajouter(session, "assistant", texte)
        guardrails.journaliser(session, outils.trace)
        return {"reponse": texte, "trace": outils.trace, "modele": modele, "mode": self.llm.nom,
                "dois_non_verifies": dois_inconnus}


def texte_brut(markdown: str) -> str:
    """Version texte pour WhatsApp (gras Markdown -> *gras* WhatsApp)."""
    return re.sub(r"\*\*(.+?)\*\*", r"*\1*", markdown)
