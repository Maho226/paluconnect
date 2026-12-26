"""Réseau réel de collaboration scientifique sur le paludisme (OpenAlex) → fichiers pour Gephi.

Prérequis : python -m pip install requests
            une clé d'API OpenAlex gratuite (compte sur openalex.org, puis openalex.org/settings/api)
Utilisation :
  python collecte_openalex.py --cle VOTRE_CLE
  python collecte_openalex.py --cle VOTRE_CLE --pays BF,ML,NE,SN,CI --debut 2021 --fin 2025
Options : --theme (défaut malaria), --pays (codes ISO, défaut BF), --debut/--fin (années),
          --max (nombre max de publications, défaut 3000), --max-auteurs (ignore les articles
          à très nombreux auteurs, défaut 30 : ils créent des liens artificiels).

Produit dans le dossier resultats/ :
  auteurs_noeuds.csv / auteurs_liens.csv            réseau de cosignature entre chercheurs
  institutions_noeuds.csv / institutions_liens.csv  réseau entre institutions (CNRFP, IRSS, Muraz…)
  pays_noeuds.csv / pays_liens.csv                  réseau entre pays (place du Burkina, dépendance Nord/Sud)
  publications.csv                                  la liste des articles utilisés (preuve des données réelles)
  auteurs_articles.csv                              qui a signé quel article (recherche d'experts par thème)
Poids d'un lien = nombre d'articles cosignés. Séparateur ; (import Gephi : Fichier > Importer une feuille de calcul).
"""

import argparse
import csv
import itertools
import os
import time
from collections import Counter, defaultdict

import requests

API = "https://api.openalex.org/works"


def court(url):
    return (url or "").rsplit("/", 1)[-1]


def recuperer(cle, theme, pays, debut, fin, maximum):
    filtre = (f"title_and_abstract.search:{theme},authorships.countries:{'|'.join(pays)},"
              f"publication_year:{debut}-{fin},type:article")
    params = {"filter": filtre, "per-page": 200, "cursor": "*", "api_key": cle,
              "select": "id,doi,title,publication_year,cited_by_count,authorships"}
    articles = []
    while params["cursor"] and len(articles) < maximum:
        r = requests.get(API, params=params, timeout=60)
        if r.status_code != 200:
            raise SystemExit(f"Erreur OpenAlex {r.status_code} : {r.text[:300]}")
        page = r.json()
        if not articles:
            print(f"{page['meta']['count']} articles correspondent au filtre ; collecte de {maximum} au plus.")
        articles += page["results"]
        params["cursor"] = page["meta"].get("next_cursor")
        print(f"  {len(articles)} articles récupérés", end="\r")
        time.sleep(0.2)
    print()
    return articles[:maximum]


def ecrire(chemin, entetes, lignes):
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(entetes)
        w.writerows(lignes)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cle", default=os.environ.get("OPENALEX_CLE"))
    p.add_argument("--theme", default="malaria")
    p.add_argument("--pays", default="BF")
    p.add_argument("--debut", type=int, default=2020)
    p.add_argument("--fin", type=int, default=2025)
    p.add_argument("--max", type=int, default=3000)
    p.add_argument("--max-auteurs", type=int, default=30)
    a = p.parse_args()
    if not a.cle:
        raise SystemExit("Clé manquante : --cle VOTRE_CLE (gratuite sur openalex.org/settings/api).")
    pays_cibles = [c.strip().upper() for c in a.pays.split(",") if c.strip()]

    articles = recuperer(a.cle, a.theme, pays_cibles, a.debut, a.fin, a.max)

    nom_aut, inst_aut, pays_aut = {}, defaultdict(Counter), defaultdict(Counter)
    pubs_aut, cit_aut = Counter(), Counter()
    nom_inst, pays_inst, type_inst, pubs_inst = {}, {}, {}, Counter()
    pubs_pays = Counter()
    l_aut, l_inst, l_pays = Counter(), Counter(), Counter()
    lignes_pub, ignores = [], 0
    aut_art = []  # lien auteur -> article, pour la recherche d'experts par thème

    for art in articles:
        auts = art.get("authorships") or []
        lignes_pub.append([court(art["id"]), art.get("doi") or "", (art.get("title") or "").replace(";", ","),
                           art.get("publication_year"), art.get("cited_by_count", 0), len(auts)])
        if len(auts) > a.max_auteurs:
            ignores += 1
            continue
        ids_a, ids_i, ids_p = set(), set(), set()
        for au in auts:
            aid = court((au.get("author") or {}).get("id"))
            if not aid:
                continue
            ids_a.add(aid)
            nom_aut[aid] = au["author"].get("display_name") or aid
            for ins in au.get("institutions") or []:
                iid = court(ins.get("id"))
                if not iid:
                    continue
                ids_i.add(iid)
                inst_aut[aid][iid] += 1
                nom_inst[iid] = ins.get("display_name") or iid
                pays_inst[iid] = ins.get("country_code") or ""
                type_inst[iid] = ins.get("type") or ""
            for c in au.get("countries") or []:
                ids_p.add(c)
                pays_aut[aid][c] += 1
        for aid in ids_a:
            aut_art.append([aid, court(art["id"])])
            pubs_aut[aid] += 1
            cit_aut[aid] += art.get("cited_by_count", 0)
        for iid in ids_i:
            pubs_inst[iid] += 1
        for c in ids_p:
            pubs_pays[c] += 1
        for ens, liens in ((ids_a, l_aut), (ids_i, l_inst), (ids_p, l_pays)):
            for x, y in itertools.combinations(sorted(ens), 2):
                liens[(x, y)] += 1

    os.makedirs("resultats", exist_ok=True)
    os.chdir("resultats")
    principale = lambda cnt: cnt.most_common(1)[0][0] if cnt else ""
    ecrire("auteurs_noeuds.csv", ["Id", "Label", "Institution", "Pays", "Publications", "Citations"],
           [[x, nom_aut[x], nom_inst.get(principale(inst_aut[x]), ""), principale(pays_aut[x]),
             pubs_aut[x], cit_aut[x]] for x in pubs_aut])
    ecrire("institutions_noeuds.csv", ["Id", "Label", "Pays", "Categorie", "Publications"],
           [[x, nom_inst[x], pays_inst[x], type_inst[x], pubs_inst[x]] for x in pubs_inst])
    ecrire("pays_noeuds.csv", ["Id", "Label", "Pays_cible", "Publications"],
           [[c, c, "oui" if c in pays_cibles else "non", n] for c, n in pubs_pays.items()])
    for nom, liens in (("auteurs", l_aut), ("institutions", l_inst), ("pays", l_pays)):
        ecrire(f"{nom}_liens.csv", ["Source", "Target", "Type", "Weight"],
               [[x, y, "Undirected", n] for (x, y), n in liens.items()])
    ecrire("auteurs_articles.csv", ["auteur_id", "openalex_id"], aut_art)
    ecrire("publications.csv", ["openalex_id", "doi", "titre", "annee", "citations", "nb_auteurs"], lignes_pub)

    print(f"{len(articles)} articles ({ignores} ignorés car > {a.max_auteurs} auteurs)")
    print(f"Chercheurs : {len(pubs_aut)} nœuds, {len(l_aut)} liens | Institutions : {len(pubs_inst)} nœuds, "
          f"{len(l_inst)} liens | Pays : {len(pubs_pays)} nœuds, {len(l_pays)} liens")
    print("Institutions les plus actives :")
    for iid, n in pubs_inst.most_common(8):
        print(f"  {n:4d}  {nom_inst[iid]} ({pays_inst[iid]})")
    print("Fichiers écrits dans le dossier resultats/")


if __name__ == "__main__":
    main()
