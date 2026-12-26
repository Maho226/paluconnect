import pytest

from app.tools import Outils, Reseau, executer


@pytest.fixture(scope="module")
def outils():
    return Outils(Reseau())


def test_reseau_charge_donnees_reelles(outils):
    assert len(outils.r.auteurs) == 3027
    assert len(outils.r.institutions) == 675


def test_chercher_chercheur(outils):
    res = outils.chercher_chercheur("soulama")
    assert res[0]["nom"] == "Issiaka Soulama"


def test_recommandations_hors_communaute(outils):
    id_ = outils.chercher_chercheur("Issiaka Soulama")[0]["id"]
    com = outils.r.auteurs[id_]["c"]
    res = outils.recommander_partenaires(id_, "afrique", 3)
    assert len(res["recommandations"]) == 3
    assert all(x["communaute"] != com for x in res["recommandations"])
    assert res["recommandations"][0]["pays"] == "Mali"


def test_partenaires_pays(outils):
    res = outils.partenaires_pays_burkina(3)
    assert res["partenaires"][0] == {"pays": "Royaume-Uni", "afrique": False, "articles_communs": 188}


def test_verifier_doi(outils):
    assert outils.verifier_doi("https://doi.org/10.1038/s41598-021-96759-w")["verifie"] is True
    assert outils.verifier_doi("10.9999/faux")["verifie"] is False


def test_outil_inconnu_refuse(outils):
    assert "erreur" in executer(outils, "supprimer_tout", {})
    assert "erreur" in executer(outils, "profil_reseau", {"id": 999999})
