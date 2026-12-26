"""Canal WhatsApp Business (Meta Cloud API) — expérimental.

Configuration (voir .env.example) : WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_VERIFY_TOKEN.
Meta appelle GET /webhook/whatsapp pour vérifier l'URL, puis POST pour chaque message reçu.
"""

import httpx

from . import config

API = "https://graph.facebook.com/v21.0"


def extraire_messages(payload: dict) -> list[tuple[str, str]]:
    """Renvoie [(numéro de l'expéditeur, texte)] pour les messages texte du webhook."""
    res = []
    for entree in payload.get("entry", []):
        for changement in entree.get("changes", []):
            for m in changement.get("value", {}).get("messages", []):
                if m.get("type") == "text":
                    res.append((m["from"], m["text"]["body"]))
    return res


def envoyer(numero: str, texte: str) -> None:
    if not (config.WHATSAPP_TOKEN and config.WHATSAPP_PHONE_ID):
        return
    httpx.post(f"{API}/{config.WHATSAPP_PHONE_ID}/messages", timeout=30,
               headers={"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"},
               json={"messaging_product": "whatsapp", "to": numero, "type": "text", "text": {"body": texte[:4000]}})
