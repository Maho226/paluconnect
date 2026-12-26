"""Les outils (Tools) de l'agent PaluConnect.

Chaque outil est une fonction Python qui interroge les données réelles (réseau OpenAlex analysé par
sna/analyse_reseau.py). Le modèle ne voit que leur nom, leur description et leur schéma d'entrée
(SCHEMAS) ; c'est le Harness (app/agent.py) qui les exécute et lui renvoie le résultat.
"""

from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from functools import cached_property

from . import config

AFRIQUE = set("DZ AO BJ BW BF BI CV CM CF TD KM CG CD CI DJ EG GQ ER SZ ET GA GM GH GN GW KE LS LR LY MG MW ML "
              "MR MU MA MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW RE".split())
NOMS_PAYS = {"BF": "Burkina Faso", "GB": "Royaume-Uni", "US": "États-Unis", "FR": "France", "BE": "Belgique",
             "NL": "Pays-Bas", "ML": "Mali", "CH": "Suisse", "DE": "Allemagne", "SN": "Sénégal", "KE": "Kenya",
             "CI": "Côte d'Ivoire", "GH": "Ghana", "ES": "Espagne", "CA": "Canada", "IT": "Italie", "NG": "Nigeria",
             "TZ": "Tanzanie", "UG": "Ouganda", "BJ": "Bénin", "NE": "Niger", "TG": "Togo", "CM": "Cameroun",
             "GM": "Gambie", "ZA": "Afrique du Sud", "SE": "Suède", "DK": "Danemark", "AU": "Australie",
             "MZ": "Mozambique", "GA": "Gabon", "CD": "RD Congo", "GN": "Guinée", "MW": "Malawi", "ZM": "Zambie",
             "RW": "Rwanda", "ET": "Éthiopie", "TD": "Tchad", "MG": "Madagascar", "TH": "Thaïlande", "IN": "Inde"}


def nom_pays(code: str) -> str:
    return NOMS_PAYS.get(code, code or "inconnu")


def normaliser(texte: str) -> str:
    """Minuscules sans accents, pour comparer des noms et des mots-clés."""
    return unicodedata.normalize("NFD", str(texte or "")).encode("ascii", "ignore").decode().lower()


class Reseau:
    """Données chargées une seule fois : chercheurs, institutions, pays, publications."""

    def __init__(self, fichier=config.FICHIER_GRAPHE, dossier=config.DOSSIER_RESULTATS):
        d = json.loads(fichier.read_text(encoding="utf-8"))
        self.auteurs = d["auteurs"]
        self.institutions = d["institutions"]
        self.taille_com = d["auteurs_comsize"]
        self.pays_bf = d["pays_bf"]
        self.pubs = d["pubs"]  # [openalex_id, titre, année, doi, citations, nombre d'auteurs]
        self.dossier = dossier
        self.index_id = {a["id"]: i for i, a in enumerate(self.auteurs)}

    @property
    def articles_retenus(self) -> int:
        """Articles utilisés pour les réseaux (ceux de plus de 30 auteurs sont écartés à la collecte)."""
        return sum(1 for p in self.pubs if p[5] <= 30)

    @cached_property
    def dois(self) -> set[str]:
        return {normaliser(p[3]).replace("https://doi.org/", "") for p in self.pubs if p[3]}

    @cached_property
    def articles_par_auteur(self) -> dict[int, list[int]] | None:
        """Lien auteur -> articles (fichier auteurs_articles.csv de la collecte), s'il existe."""
        f = self.dossier / "auteurs_articles.csv"
        if not f.exists():
            return None
        pos = {p[0]: k for k, p in enumerate(self.pubs)}
        res = defaultdict(list)
        with f.open(encoding="utf-8") as fh:
            for ligne in csv.DictReader(fh, delimiter=";"):
                i, k = self.index_id.get(ligne["auteur_id"]), pos.get(ligne["openalex_id"])
                if i is not None and k is not None:
                    res[i].append(k)
        return dict(res)

    def fiche(self, i: int) -> dict:
        a = self.auteurs[i]
        return {"id": i, "nom": a["n"], "institution": a["i"], "pays": nom_pays(a["p"]),
                "publications": a["pub"], "citations": a.get("cit", 0), "communaute": a["c"]}


class Outils:
    """Implémentation des outils. Chaque appel est noté dans self.trace (affiché dans « coulisses »)."""

    def __init__(self, reseau: Reseau):
        self.r = reseau
        self.trace: list[dict] = []

    def _log(self, nom: str, entree: dict, resume: str) -> None:
        self.trace.append({"outil": nom, "entree": entree, "resume": resume})

    def _auteur(self, id_) -> dict:
        try:
            return self.r.auteurs[int(id_)]
        except (ValueError, IndexError, TypeError):
            raise ValueError(f"identifiant de chercheur inconnu : {id_}")

    # --- 1 -------------------------------------------------------------------------------------------
    def chercher_chercheur(self, nom: str) -> list[dict] | dict:
        mots = [m for m in normaliser(nom).split() if len(m) > 1]
        trouves = [i for i, a in enumerate(self.r.auteurs) if mots and all(m in normaliser(a["n"]) for m in mots)]
        trouves.sort(key=lambda i: -self.r.auteurs[i]["pub"])
        res = [self.r.fiche(i) for i in trouves[:5]]
        self._log("chercher_chercheur", {"nom": nom},
                  f"{len(res)} résultat(s) : " + ", ".join(x["nom"] for x in res) if res else "aucun résultat")
        return res or {"resultat": "aucun chercheur de ce nom dans le réseau"}

    # --- 2 -------------------------------------------------------------------------------------------
    def profil_reseau(self, id: int) -> dict:
        a = self._auteur(id)
        n = len(self.r.auteurs)
        res = {**self.r.fiche(int(id)), "degre": a["d"], "rang_pagerank": f"{a['rpr']} / {n}",
               "rang_intermediarite": f"{a['rbt']} / {n}", "taille_communaute": self.r.taille_com[a["c"]],
               "coauteurs_principaux": [{"nom": self.r.auteurs[j]["n"], "institution": self.r.auteurs[j]["i"],
                                         "pays": nom_pays(self.r.auteurs[j]["p"]), "articles_communs": w,
                                         "meme_communaute": self.r.auteurs[j]["c"] == a["c"]} for j, w in a["v"][:5]]}
        self._log("profil_reseau", {"id": id},
                  f"{a['n']} : {a['d']} co-auteurs, communauté {a['c']} ({res['taille_communaute']} chercheurs), "
                  f"PageRank {a['rpr']}e")
        return res

    # --- 3 : le Skill « recommander-collaborateurs » ----------------------------------------------------
    def recommander_partenaires(self, id: int, priorite: str = "afrique", n: int = 5) -> dict:
        """Candidats hors de la communauté du chercheur, joignables par un co-auteur commun (distance 2).
        Score = somme des liens via les co-auteurs communs × bonus « pont » (intermédiarité) × bonus Afrique."""
        a = self._auteur(id)
        i0, n = int(id), max(1, min(int(n or 5), 10))
        directs = {j for j, _ in a["v"]}
        score, via = Counter(), defaultdict(Counter)
        for u, w1 in a["v"]:
            for v, w2 in self.r.auteurs[u]["v"]:
                if v == i0 or v in directs or self.r.auteurs[v]["c"] == a["c"]:
                    continue
                score[v] += min(w1, w2)
                via[v][u] += min(w1, w2)

        def bonus(v):
            b = self.r.auteurs[v]
            f = 1 + math.log1p(b["bt"])
            if b["p"] in AFRIQUE and b["p"] != "BF":
                f *= 2.5 if priorite == "afrique" else 1.2
            return f

        cand = sorted(((v, s * bonus(v)) for v, s in score.items()), key=lambda t: -t[1])
        methode = "co-auteur commun, hors communauté"
        if not cand:  # chercheur isolé : on propose des chercheurs influents d'autres communautés
            methode = "chercheurs influents d'autres communautés (aucun co-auteur commun)"
            cand = sorted(((v, b["pr"] * (2 if b["p"] in AFRIQUE and b["p"] != "BF" else 1))
                           for v, b in enumerate(self.r.auteurs) if b["c"] != a["c"]), key=lambda t: -t[1])
        recos = [{**self.r.fiche(v), "score": round(s, 1),
                  "relie_par": [self.r.auteurs[u]["n"] for u, _ in via[v].most_common(3)] if v in via else [],
                  "role_de_pont": self.r.auteurs[v]["rbt"] <= 150} for v, s in cand[:n]]
        self._log("recommander_partenaires", {"id": id, "priorite": priorite, "n": n},
                  f"{len(cand)} candidat(s) ; retenus : " + ", ".join(f"{x['nom']} ({x['pays']})" for x in recos))
        return {"chercheur": a["n"], "methode": methode, "recommandations": recos}

    # --- 4 -------------------------------------------------------------------------------------------
    def institutions_cles(self, critere: str = "intermediarite", n: int = 8, pays: str | None = None) -> list[dict]:
        cle = {"pagerank": "pr", "degre": "d"}.get(critere, "bt")
        liste = range(len(self.r.institutions))
        if pays:
            liste = [i for i in liste if self.r.institutions[i]["p"] == pays.upper()
                     or normaliser(pays) in normaliser(nom_pays(self.r.institutions[i]["p"]))]
        top = sorted(liste, key=lambda i: -self.r.institutions[i][cle])[:max(1, min(int(n or 8), 15))]
        res = [{"institution": self.r.institutions[i]["n"], "pays": nom_pays(self.r.institutions[i]["p"]),
                "partenaires": self.r.institutions[i]["d"], "articles": self.r.institutions[i]["pub"],
                "communaute": self.r.institutions[i]["c"]} for i in top]
        self._log("institutions_cles", {"critere": critere, "n": n, "pays": pays},
                  ", ".join(x["institution"] for x in res[:4]))
        return res

    # --- 5 -------------------------------------------------------------------------------------------
    def partenaires_pays_burkina(self, n: int = 10) -> dict:
        res = [{"pays": nom_pays(c), "afrique": c in AFRIQUE, "articles_communs": w}
               for c, w in self.r.pays_bf[:max(1, min(int(n or 10), 30))]]
        self._log("partenaires_pays_burkina", {"n": n}, ", ".join(f"{x['pays']} {x['articles_communs']}" for x in res[:5]))
        return {"articles_du_corpus": self.r.articles_retenus, "partenaires": res}

    # --- 6 -------------------------------------------------------------------------------------------
    def rechercher_publications(self, mots_cles: str, n: int = 6) -> list[dict] | dict:
        mots = [m for m in re.split(r"[\s,;]+", normaliser(mots_cles)) if len(m) > 2]
        trouves = [p for p in self.r.pubs if mots and all(m in normaliser(p[1]) for m in mots)]
        trouves.sort(key=lambda p: -p[4])
        res = [{"titre": p[1], "annee": p[2], "doi": p[3] or "non renseigné", "citations": p[4]}
               for p in trouves[:max(1, min(int(n or 6), 10))]]
        self._log("rechercher_publications", {"mots_cles": mots_cles, "n": n}, f"{len(res)} article(s)")
        return res or {"resultat": "aucun article du corpus ne contient tous ces mots (titres en anglais)"}

    # --- 7 -------------------------------------------------------------------------------------------
    def experts_par_theme(self, mots_cles: str, n: int = 5) -> list[dict] | dict:
        """Chercheurs ayant le plus d'articles dont le titre contient les mots-clés."""
        lien = self.r.articles_par_auteur
        if lien is None:
            self._log("experts_par_theme", {"mots_cles": mots_cles}, "fichier auteurs_articles.csv absent")
            return {"resultat": "lien auteur-article non disponible : relancer collecte/collecte_openalex.py"}
        mots = [m for m in re.split(r"[\s,;]+", normaliser(mots_cles)) if len(m) > 2]
        ok = {k for k, p in enumerate(self.r.pubs) if mots and all(m in normaliser(p[1]) for m in mots)}
        compte = Counter({i: sum(k in ok for k in ks) for i, ks in lien.items()})
        res = [{**self.r.fiche(i), "articles_sur_le_theme": c} for i, c in compte.most_common(max(1, min(int(n or 5), 10))) if c]
        self._log("experts_par_theme", {"mots_cles": mots_cles, "n": n}, ", ".join(x["nom"] for x in res) or "aucun")
        return res or {"resultat": "aucun chercheur trouvé sur ce thème"}

    # --- 8 : garde-fou ---------------------------------------------------------------------------------
    def verifier_doi(self, doi: str) -> dict:
        d = normaliser(doi).replace("https://doi.org/", "").strip()
        ok = d in self.r.dois
        self._log("verifier_doi", {"doi": doi}, "présent dans le corpus" if ok else "INCONNU du corpus")
        return {"doi": doi, "verifie": ok}

    # --- 9 -------------------------------------------------------------------------------------------
    def appels_financement(self, mots_cles: str = "") -> list[dict] | dict:
        """Appels à projets saisis dans data/appels_financement.json (veille hebdomadaire, à alimenter)."""
        f = config.FICHIER_APPELS
        appels = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        mots = [m for m in normaliser(mots_cles).split() if len(m) > 2]
        res = [a for a in appels if all(m in normaliser(json.dumps(a, ensure_ascii=False)) for m in mots)]
        self._log("appels_financement", {"mots_cles": mots_cles}, f"{len(res)} appel(s)")
        return res or {"resultat": "aucun appel à projets enregistré pour l'instant (veille non alimentée)"}


SCHEMAS = [
    {"name": "chercher_chercheur", "description": "Trouve un chercheur du réseau par son nom (ou une partie). Renvoie id, institution, pays, publications, communauté.",
     "input_schema": {"type": "object", "properties": {"nom": {"type": "string"}}, "required": ["nom"]}},
    {"name": "profil_reseau", "description": "Position d'un chercheur dans le réseau : degré, rangs PageRank et intermédiarité, communauté Louvain, principaux co-auteurs.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
    {"name": "recommander_partenaires", "description": "Skill recommander-collaborateurs : partenaires hors de la communauté du chercheur, joignables par un co-auteur commun, classés par proximité, rôle de pont et priorité Afrique.",
     "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}, "priorite": {"type": "string", "enum": ["afrique", "tous"]}, "n": {"type": "integer"}}, "required": ["id"]}},
    {"name": "institutions_cles", "description": "Institutions les plus centrales (critère intermediarite, pagerank ou degre), filtrables par pays.",
     "input_schema": {"type": "object", "properties": {"critere": {"type": "string", "enum": ["intermediarite", "pagerank", "degre"]}, "n": {"type": "integer"}, "pays": {"type": "string"}}}},
    {"name": "partenaires_pays_burkina", "description": "Pays qui cosignent le plus avec le Burkina Faso (nombre d'articles communs).",
     "input_schema": {"type": "object", "properties": {"n": {"type": "integer"}}}},
    {"name": "rechercher_publications", "description": "Articles du corpus dont le titre contient des mots-clés EN ANGLAIS (ex. insecticide resistance, vaccine).",
     "input_schema": {"type": "object", "properties": {"mots_cles": {"type": "string"}, "n": {"type": "integer"}}, "required": ["mots_cles"]}},
    {"name": "experts_par_theme", "description": "Chercheurs ayant le plus d'articles sur un thème (mots-clés EN ANGLAIS).",
     "input_schema": {"type": "object", "properties": {"mots_cles": {"type": "string"}, "n": {"type": "integer"}}, "required": ["mots_cles"]}},
    {"name": "verifier_doi", "description": "Garde-fou : vérifie qu'un DOI appartient bien au corpus avant de le citer.",
     "input_schema": {"type": "object", "properties": {"doi": {"type": "string"}}, "required": ["doi"]}},
    {"name": "appels_financement", "description": "Appels à projets enregistrés par la veille, filtrés par mots-clés.",
     "input_schema": {"type": "object", "properties": {"mots_cles": {"type": "string"}}}},
]


def executer(outils: Outils, nom: str, entree: dict):
    """Point d'entrée unique du Harness : exécute l'outil demandé par le modèle."""
    fonction = getattr(outils, nom, None)
    if fonction is None or nom.startswith("_") or nom not in {s["name"] for s in SCHEMAS}:
        return {"erreur": f"outil inconnu : {nom}"}
    try:
        return fonction(**(entree or {}))
    except (TypeError, ValueError) as e:
        outils._log(nom, entree, f"erreur : {e}")
        return {"erreur": str(e)}
