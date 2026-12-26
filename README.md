# PaluConnect

**Agent intelligent de mise en relation des chercheurs sur le paludisme au Burkina Faso**, fondé sur l'analyse du réseau réel des cosignatures scientifiques (OpenAlex).

Projet final ESMT 2026-2027 — *Agent intelligent* (M. Amon Bazongo) — Mohamed KABORE.

Le projet relie trois dimensions :

1. **Analyse des réseaux (SNA)** : collecte de 658 articles réels (625 retenus) sur le paludisme avec au moins un auteur basé au Burkina (2020-2025), puis réseaux de cosignature des chercheurs, des institutions et des pays, analysés avec Gephi et NetworkX (Louvain, PageRank, intermédiarité).
2. **Agent intelligent** : PaluConnect recommande des partenaires hors des cercles habituels, en priorité africains, à partir de ces résultats. Il s'appuie sur des Skills, des outils, deux modèles Claude et un Harness FastAPI avec garde-fous.
3. **Entrepreneuriat** : abonnements institutionnels, freemium pour les doctorants, études sur mesure (voir la présentation).

## Architecture

```mermaid
flowchart LR
    U1[Interface web] --> API
    U2[WhatsApp Business] --> API
    subgraph Harness [Harness - FastAPI]
        API[/api/chat/] --> A[Boucle agent<br>app/agent.py]
        A --> S[Skills<br>app/skills/*/SKILL.md]
        A --> M[Mémoire SQLite]
        A --> G[Garde-fous<br>DOI vérifiés, journal, brouillons]
    end
    A <--> LLM[Claude Haiku / Sonnet<br>ou agent de démonstration]
    A --> T[Outils<br>app/tools.py]
    T --> D[(data/graph.json<br>réseau analysé)]
    C[collecte/collecte_openalex.py] --> R[(data/resultats/*.csv)]
    R --> SNA[sna/analyse_reseau.py] --> D
    R --> GE[Gephi]
```

| Brique | Fichier | Rôle |
|---|---|---|
| Collecte | `collecte/collecte_openalex.py` | Interroge l'API OpenAlex et écrit les CSV des réseaux (format Gephi) |
| SNA | `sna/analyse_reseau.py` | Communautés Louvain, PageRank, intermédiarité → `data/graph.json` |
| Outils | `app/tools.py` | 9 outils : `chercher_chercheur`, `profil_reseau`, `recommander_partenaires`, `institutions_cles`, `partenaires_pays_burkina`, `rechercher_publications`, `experts_par_theme`, `verifier_doi`, `appels_financement` |
| Skills | `app/skills/` | `recommander-collaborateurs`, `veille-financement` : procédures ajoutées aux instructions du modèle |
| Modèles | `app/llm.py`, `app/agent.py` | Claude Haiku (dialogue) et Claude Sonnet (recommandation, rédaction), choisis par `choisir_modele` ; agent de démonstration à règles sans clé API |
| Harness | `app/agent.py`, `app/main.py` | Boucle agent : le modèle demande un outil, le Harness l'exécute et renvoie le résultat, jusqu'à la réponse finale |
| Mémoire | `app/memory.py` | Historique des conversations par session (SQLite) |
| Garde-fous | `app/guardrails.py` | DOI cités vérifiés dans le corpus, journal des actions (`var/journal.jsonl`), courriels toujours en brouillon |
| Interface | `web/index.html` | Discussion et « coulisses de l'agent » (outils appelés) |
| WhatsApp | `app/whatsapp.py` | Webhook Meta Cloud API (expérimental) |

## Démarrer en local

Prérequis : Python 3.12 (ou 3.11+).

```bash
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash) ; sous Linux/Mac : source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # puis renseigner ANTHROPIC_API_KEY (facultatif)
uvicorn app.main:app --reload
```

Ouvrir http://localhost:8000.

- **Sans clé API**, l'application tourne en **mode démonstration** : un agent à règles suit les mêmes Skills et appelle les mêmes outils.
- **Avec `ANTHROPIC_API_KEY`**, c'est Claude qui raisonne et choisit les outils.

Avec Docker :

```bash
docker compose up --build
```

## Refaire la collecte et l'analyse

```bash
python collecte/collecte_openalex.py --cle VOTRE_CLE_OPENALEX   # écrit resultats/*.csv
mv resultats/*.csv data/resultats/
python sna/analyse_reseau.py                                     # écrit data/graph.json
```

Les fichiers `data/resultats/*_noeuds.csv` et `*_liens.csv` s'importent directement dans Gephi (séparateur `;`).

La recherche d'experts par thème (`experts_par_theme`) utilise `auteurs_articles.csv`, produit par la version actuelle du script de collecte.

## Tests

```bash
pytest -q
```

Les tests tournent en mode démonstration (aucun appel payant) et sont lancés automatiquement par GitHub Actions à chaque push (`.github/workflows/ci.yml`), avec un build de l'image Docker.

## Données et limites

- Source : [OpenAlex](https://openalex.org) (licence CC0), collecte du 24/12/2026 : articles « malaria » 2020-2025 avec au moins un auteur affilié au Burkina Faso. Les articles de plus de 30 auteurs sont écartés des réseaux.
- Les cosignatures ne montrent pas toutes les collaborations (projets sans publication, échanges informels).
- La veille des financements (`data/appels_financement.json`) est vide tant qu'elle n'est pas alimentée : l'agent le dit au lieu d'inventer.
- Le canal WhatsApp n'a pas été testé avec un compte Meta réel.

## Licence

MIT.
