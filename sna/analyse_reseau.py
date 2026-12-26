"""Analyse des réseaux (SNA) : calcule communautés et centralités, et prépare data/graph.json pour l'agent.

Entrée  : les CSV produits par collecte/collecte_openalex.py (dossier data/resultats/)
Sortie  : data/graph.json (chercheurs, institutions, pays partenaires du Burkina, publications)
          + un résumé des mesures affiché à l'écran (les mêmes que dans Gephi)

Utilisation : python sna/analyse_reseau.py [--entree data/resultats] [--sortie data/graph.json]
"""

import argparse
import json
from pathlib import Path

import networkx as nx
import pandas as pd
from networkx.algorithms.community import louvain_communities, modularity


def charger(dossier: Path, nom: str) -> nx.Graph:
    """Construit un graphe non dirigé pondéré à partir de <nom>_noeuds.csv et <nom>_liens.csv."""
    # keep_default_na=False : sinon le code pays « NA » (Namibie) serait lu comme une valeur manquante
    noeuds = pd.read_csv(dossier / f"{nom}_noeuds.csv", sep=";", keep_default_na=False)
    liens = pd.read_csv(dossier / f"{nom}_liens.csv", sep=";", keep_default_na=False)
    g = nx.Graph()
    for ligne in noeuds.to_dict("records"):
        g.add_node(ligne["Id"], **ligne)
    for s, t, w in liens[["Source", "Target", "Weight"]].itertuples(index=False):
        g.add_edge(s, t, weight=int(w))
    return g


def mesurer(g: nx.Graph, nom: str, echantillon_betweenness: int | None) -> tuple[list[dict], list[int]]:
    """Louvain + PageRank + intermédiarité ; renvoie une ligne par nœud et la taille des communautés."""
    communautes = sorted(louvain_communities(g, weight="weight", seed=1), key=len, reverse=True)
    cid = {x: i for i, c in enumerate(communautes) for x in c}
    pr = nx.pagerank(g, weight="weight")
    bt = nx.betweenness_centrality(g, k=echantillon_betweenness, seed=1)
    print(f"\n== {nom} : {g.number_of_nodes()} nœuds, {g.number_of_edges()} liens, "
          f"densité {nx.density(g):.4f}, {len(communautes)} communautés, "
          f"modularité {modularity(g, communautes, weight='weight'):.3f}, "
          f"clustering moyen {nx.average_clustering(g):.3f}")

    ids = list(g.nodes())
    index = {x: i for i, x in enumerate(ids)}
    lignes = []
    for x in ids:
        a = g.nodes[x]
        ligne = {"id": x, "n": a["Label"], "i": a.get("Institution", ""), "p": str(a.get("Pays", "")),
                 "pub": int(a.get("Publications") or 0), "c": cid[x], "pr": round(pr[x] * 1e4, 2),
                 "bt": round(bt[x] * 1e3, 2), "d": g.degree(x),
                 # voisins triés par nombre d'articles cosignés : [index du voisin, poids]
                 "v": [[index[y], g[x][y]["weight"]] for y in sorted(g[x], key=lambda y: -g[x][y]["weight"])]}
        if "Citations" in a:
            ligne["cit"] = int(a.get("Citations") or 0)
        lignes.append(ligne)
    for cle, rang in (("pr", "rpr"), ("bt", "rbt")):  # rangs (1 = le plus central)
        for r, i in enumerate(sorted(range(len(lignes)), key=lambda i: -lignes[i][cle]), 1):
            lignes[i][rang] = r
    top = sorted(lignes, key=lambda l: l["rbt"])[:5]
    print("   Top intermédiarité : " + " | ".join(f"{l['n']} ({l['p']})" for l in top))
    return lignes, [len(c) for c in communautes]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--entree", default="data/resultats")
    p.add_argument("--sortie", default="data/graph.json")
    a = p.parse_args()
    dossier = Path(a.entree)

    sortie = {}
    sortie["auteurs"], sortie["auteurs_comsize"] = mesurer(charger(dossier, "auteurs"), "Chercheurs", 600)
    sortie["institutions"], sortie["institutions_comsize"] = mesurer(charger(dossier, "institutions"), "Institutions", None)

    pays = pd.read_csv(dossier / "pays_liens.csv", sep=";", keep_default_na=False)
    bf = pays[(pays.Source == "BF") | (pays.Target == "BF")]
    sortie["pays_bf"] = sorted(([r.Target if r.Source == "BF" else r.Source, int(r.Weight)] for r in bf.itertuples()),
                               key=lambda t: -t[1])
    pubs = pd.read_csv(dossier / "publications.csv", sep=";", keep_default_na=False)
    sortie["pubs"] = [[r.openalex_id, r.titre, int(r.annee), r.doi, int(r.citations), int(r.nb_auteurs)]
                      for r in pubs.itertuples()]

    Path(a.sortie).write_text(json.dumps(sortie, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"\n{a.sortie} écrit ({Path(a.sortie).stat().st_size / 1e6:.1f} Mo)")


if __name__ == "__main__":
    main()
