"""API FastAPI de PaluConnect : interface web, discussion avec l'agent, webhook WhatsApp.

Lancer en local : uvicorn app.main:app --reload   puis ouvrir http://localhost:8000
"""

from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import config, whatsapp
from .agent import Agent, texte_brut

app = FastAPI(title="PaluConnect", version="1.0.0",
              description="Agent de mise en relation des chercheurs sur le paludisme (réseau OpenAlex).")
WEB = Path(__file__).resolve().parent.parent / "web"
_agent: Agent | None = None


def agent() -> Agent:
    global _agent
    if _agent is None:  # chargé au premier appel (données du réseau + modèle)
        _agent = Agent()
    return _agent


class Demande(BaseModel):
    session: str = Field(..., min_length=1, max_length=100, description="identifiant de la conversation")
    message: str = Field(..., min_length=1, max_length=2000)


@app.get("/")
def accueil():
    return FileResponse(WEB / "index.html")


@app.get("/api/sante")
def sante():
    a = agent()
    return {"statut": "ok", "mode": a.llm.nom, "chercheurs": len(a.reseau.auteurs),
            "institutions": len(a.reseau.institutions), "articles": a.reseau.articles_retenus,
            "articles_collectes": len(a.reseau.pubs)}


@app.post("/api/chat")
def chat(d: Demande):
    try:
        return agent().repondre(d.session, d.message)
    except Exception as e:  # erreur du modèle ou réseau : message lisible pour l'interface
        raise HTTPException(status_code=502, detail=f"L'agent n'a pas pu répondre : {e}")


@app.get("/webhook/whatsapp")
def verifier_webhook(mode: str = Query("", alias="hub.mode"), token: str = Query("", alias="hub.verify_token"),
                     challenge: str = Query("", alias="hub.challenge")):
    if mode == "subscribe" and config.WHATSAPP_VERIFY_TOKEN and token == config.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(challenge)
    raise HTTPException(status_code=403, detail="jeton de vérification invalide")


@app.post("/webhook/whatsapp")
async def recevoir_whatsapp(requete: Request, taches: BackgroundTasks):
    for numero, texte in whatsapp.extraire_messages(await requete.json()):
        taches.add_task(lambda n=numero, t=texte: whatsapp.envoyer(n, texte_brut(agent().repondre("wa-" + n, t)["reponse"])))
    return {"recu": True}
