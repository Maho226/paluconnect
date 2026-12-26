from fastapi.testclient import TestClient

from app import guardrails
from app.agent import Agent, choisir_modele
from app.main import app


def test_boucle_agent_suit_le_skill():
    r = Agent().repondre("t1", "Je suis Issiaka Soulama : propose-moi 3 partenaires africains hors de mon équipe")
    assert [t["outil"] for t in r["trace"]] == ["chercher_chercheur", "profil_reseau", "recommander_partenaires"]
    assert "Issaka Sagara" in r["reponse"]


def test_brouillon_jamais_envoye():
    a = Agent()
    a.repondre("t2", "Je suis Issiaka Soulama : propose-moi 3 partenaires")
    r = a.repondre("t2", "Rédige un courriel pour contacter le premier")
    assert "rien n'est envoyé" in r["reponse"]


def test_garde_fou_doi():
    texte, inconnus = guardrails.appliquer("Voir 10.9999/invente.42", Agent().reseau)
    assert inconnus == ["10.9999/invente.42"] and "Garde-fou" in texte


def test_routage_modeles():
    from app import config
    assert choisir_modele("Propose-moi des partenaires") == config.MODELE_FORT
    assert choisir_modele("Bonjour") == config.MODELE_LEGER


def test_api():
    c = TestClient(app)
    assert c.get("/api/sante").json()["chercheurs"] == 3027
    r = c.post("/api/chat", json={"session": "api", "message": "Avec quels pays le Burkina copublie-t-il le plus ?"})
    assert r.status_code == 200 and "Royaume-Uni" in r.json()["reponse"]
    assert c.get("/").status_code == 200
