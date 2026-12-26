"""Couche modèle : un même format de réponse pour Claude (API Anthropic) et pour l'agent de démonstration.

Réponse normalisée : {"stop_reason": "tool_use" | "end_turn", "content": [blocs]}
  bloc texte : {"type": "text", "text": "..."}
  bloc outil : {"type": "tool_use", "id": "...", "name": "...", "input": {...}}
"""

from __future__ import annotations

import re
import uuid

from .tools import normaliser


class ClaudeLLM:
    """Appel réel à l'API Anthropic (Messages API avec outils)."""

    nom = "claude"

    def __init__(self, api_key: str):
        import anthropic  # import ici : l'application démarre même sans le paquet en mode démo

        self.client = anthropic.Anthropic(api_key=api_key)

    def completer(self, modele: str, systeme: str, outils: list[dict], messages: list[dict]) -> dict:
        r = self.client.messages.create(model=modele, max_tokens=1500, system=systeme,
                                        tools=outils, messages=messages)
        contenu = []
        for b in r.content:
            if b.type == "text":
                contenu.append({"type": "text", "text": b.text})
            elif b.type == "tool_use":
                contenu.append({"type": "tool_use", "id": b.id, "name": b.name, "input": b.input})
        return {"stop_reason": r.stop_reason, "content": contenu}


# ------------------------------------------------------------------------------------------------------
TRADUCTIONS = {"resistance": "resistance", "insecticide": "insecticide", "insecticides": "insecticide",
               "vaccin": "vaccine", "vaccins": "vaccine", "moustique": "anopheles", "moustiques": "anopheles",
               "chimioprevention": "chemoprevention", "saisonniere": "seasonal", "enfants": "children",
               "grossesse": "pregnancy", "moustiquaire": "net", "moustiquaires": "nets", "genome": "genome",
               "artemisinine": "artemisinin", "traitement": "treatment"}


class DemoLLM:
    """Agent de démonstration à règles, sans clé API : il suit les mêmes Skills et appelle les mêmes
    outils que Claude, mais choisit ses étapes par mots-clés. Utile pour les tests et une démo hors ligne."""

    nom = "demo"

    @staticmethod
    def _tour_courant(messages: list[dict]) -> tuple[str, list[tuple[str, dict, object]]]:
        """Dernière demande de l'utilisateur et outils déjà appelés pour y répondre (nom, entrée, résultat)."""
        import json

        etapes, appels = [], {}
        for m in reversed(messages):
            if m["role"] == "user" and isinstance(m["content"], str):
                demande = m["content"]
                break
            if isinstance(m["content"], list):
                for b in m["content"]:
                    if b.get("type") == "tool_use":
                        appels[b["id"]] = (b["name"], b["input"])
                    elif b.get("type") == "tool_result":
                        etapes.append((b["tool_use_id"], json.loads(b["content"])))
        else:
            demande = ""
        etapes.reverse()
        return demande, [(*appels[i], res) for i, res in etapes if i in appels]

    @staticmethod
    def _outil(nom: str, entree: dict) -> dict:
        return {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "demo_" + uuid.uuid4().hex[:8], "name": nom, "input": entree}]}

    @staticmethod
    def _texte(t: str) -> dict:
        return {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}]}

    def completer(self, modele: str, systeme: str, outils: list[dict], messages: list[dict]) -> dict:
        demande, faits = self._tour_courant(messages)
        q = normaliser(demande)
        noms = [f[0] for f in faits]

        # 1. Demande de partenaires pour un chercheur nommé (Skill recommander-collaborateurs)
        m = re.search(r"(?:je suis|pour|de)\s+([A-Za-zÀ-ÿ'’\- ]{3,40}?)(?:\s*[:,.]|\s+propose|\s+trouve|$)", demande, re.I)
        if m and ("partenaire" in q or "collabor" in q or "recommand" in q):
            if "chercher_chercheur" not in noms:
                return self._outil("chercher_chercheur", {"nom": m.group(1).strip()})
            trouves = faits[noms.index("chercher_chercheur")][2]
            if not isinstance(trouves, list):
                return self._texte(f"Je ne trouve pas « {m.group(1).strip()} » dans le réseau des 625 articles.")
            id_ = trouves[0]["id"]
            if "profil_reseau" not in noms:
                return self._outil("profil_reseau", {"id": id_})
            if "recommander_partenaires" not in noms:
                n = int(re.search(r"\b(\d)\b", demande).group(1)) if re.search(r"\b(\d)\b", demande) else 3
                return self._outil("recommander_partenaires", {"id": id_, "priorite": "afrique" if "afric" in q else "tous", "n": n})
            p = faits[noms.index("profil_reseau")][2]
            r = faits[noms.index("recommander_partenaires")][2]
            lignes = [f"**{p['nom']}** ({p['institution']}) appartient à la communauté {p['communaute']} "
                      f"({p['taille_communaute']} chercheurs). Voici des partenaires hors de cette communauté :", ""]
            for x in r["recommandations"]:
                via = ", ".join(x["relie_par"]) or "aucun co-auteur commun"
                pont = " ; rôle de pont dans le réseau" if x["role_de_pont"] else ""
                lignes.append(f"- **{x['nom']}** — {x['institution'] or 'institution non renseignée'} ({x['pays']}) : "
                              f"communauté {x['communaute']}, présentation possible via {via}{pont}.")
            lignes += ["", "Voulez-vous un brouillon de courriel pour contacter le premier ?"]
            return self._texte("\n".join(lignes))

        # 2. Brouillon de courriel (aucun envoi)
        if "courriel" in q or "email" in q or "mail" in q or "redige" in q:
            precedent = next((m["content"] for m in reversed(messages[:-1]) if m["role"] == "assistant" and isinstance(m["content"], str)), "")
            noms_reco = re.findall(r"- \*\*(.+?)\*\*", precedent)
            dest = noms_reco[0] if noms_reco else "[nom du chercheur]"
            return self._texte(
                f"**Brouillon — à relire et valider, rien n'est envoyé.**\n\nObjet : Proposition de collaboration sur le paludisme\n\n"
                f"Bonjour {dest},\n\nJe travaille sur le paludisme au Burkina Faso et j'ai relevé vos travaux, proches des miens. "
                f"Nous avons des co-auteurs en commun, et je serais heureux d'échanger sur une collaboration, par exemple autour d'un appel à projets commun.\n\n"
                f"Seriez-vous disponible pour un court échange dans les prochaines semaines ?\n\nBien cordialement,\n[Votre nom]")

        # 3. Institutions ponts
        if "institution" in q or "pont" in q or "laboratoire" in q:
            if not faits:
                return self._outil("institutions_cles", {"critere": "intermediarite", "n": 6})
            lignes = ["Institutions qui relient le plus les autres (intermédiarité) :", ""]
            lignes += [f"- **{x['institution']}** ({x['pays']}) : {x['partenaires']} partenaires, {x['articles']} articles" for x in faits[0][2]]
            return self._texte("\n".join(lignes))

        # 4. Pays partenaires
        if "pays" in q:
            if not faits:
                return self._outil("partenaires_pays_burkina", {"n": 8})
            lignes = [f"Sur les {faits[0][2]['articles_du_corpus']} articles du corpus, les pays qui copublient le plus avec le Burkina :", ""]
            lignes += [f"- **{x['pays']}** : {x['articles_communs']} articles" + (" (Afrique)" if x["afrique"] else "") for x in faits[0][2]["partenaires"]]
            return self._texte("\n".join(lignes))

        # 5. Articles / experts sur un thème
        if "article" in q or "publication" in q or "expert" in q or "theme" in q:
            mots = " ".join(dict.fromkeys(TRADUCTIONS[w] for w in re.findall(r"[a-z]+", q) if w in TRADUCTIONS)) or "malaria"
            outil = "experts_par_theme" if "expert" in q else "rechercher_publications"
            if not faits:
                return self._outil(outil, {"mots_cles": mots, "n": 5})
            res = faits[0][2]
            if isinstance(res, dict):
                return self._texte(res.get("resultat", "Aucun résultat."))
            if outil == "experts_par_theme":
                return self._texte("\n".join([f"Chercheurs les plus actifs sur « {mots} » :", ""] +
                                             [f"- **{x['nom']}** ({x['institution']}, {x['pays']}) : {x['articles_sur_le_theme']} articles" for x in res]))
            return self._texte("\n".join([f"Articles du corpus sur « {mots} » (les plus cités) :", ""] +
                                         [f"- **{x['titre']}** ({x['annee']}), {x['citations']} citations — {x['doi']}" for x in res]))

        return self._texte("Je peux recommander des partenaires (« Je suis [nom] : propose-moi 3 partenaires africains »), "
                           "lister les institutions ponts, les pays partenaires du Burkina, ou des articles sur un thème.")
