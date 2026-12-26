---
name: recommander-collaborateurs
description: Proposer à un chercheur des partenaires hors de son équipe habituelle, en priorité africains, à partir du réseau réel de cosignatures.
---

# Recommander des collaborateurs

Utiliser ce Skill dès qu'un chercheur demande des partenaires, des collaborateurs ou des contacts.

## Procédure

1. **Identifier le chercheur** avec `chercher_chercheur`. Si plusieurs personnes portent un nom proche, demander laquelle avant d'aller plus loin.
2. **Lire sa position dans le réseau** avec `profil_reseau` : communauté (Louvain), co-auteurs principaux, rang PageRank et intermédiarité.
3. **Chercher les candidats** avec `recommander_partenaires` (priorité `afrique` sauf demande contraire). L'outil ne garde que des chercheurs :
   - d'une **autre communauté** que celle du demandeur (sortir des cercles habituels, constat SNA : modularité 0,75) ;
   - **joignables par un co-auteur commun**, qui peut faire la présentation ;
   - favorisés s'ils sont **africains hors Burkina** (constat SNA : liens Sud-Sud faibles) ou s'ils jouent un **rôle de pont**.
4. **Si un thème est donné**, croiser avec `experts_par_theme` (mots-clés en anglais).
5. **Justifier chaque proposition** : institution, pays, communauté différente, co-auteurs communs, rôle de pont. Ne jamais inventer un nom, un chiffre ou un article.

## Format de la réponse

- 3 à 5 propositions maximum, une ligne en gras par personne, puis la justification.
- Terminer par une proposition d'étape suivante (par exemple : « Voulez-vous un brouillon de courriel ? »).
