"""Chargement des Skills : chaque dossier app/skills/<nom>/SKILL.md est une procédure métier
que le Harness ajoute aux instructions du modèle."""

from pathlib import Path

DOSSIER = Path(__file__).parent / "skills"


def charger_skills(dossier: Path = DOSSIER) -> dict[str, str]:
    skills = {}
    for f in sorted(dossier.glob("*/SKILL.md")):
        texte = f.read_text(encoding="utf-8")
        corps = texte.split("---", 2)[2].strip() if texte.startswith("---") else texte
        skills[f.parent.name] = corps
    return skills


def instructions_skills() -> str:
    return "\n\n".join(f"<skill nom=\"{nom}\">\n{corps}\n</skill>" for nom, corps in charger_skills().items())
