"""Appel de l'agent LLM du simulateur de combat (voir CLAUDE.md).

L'agent est sans etat : chaque appel recoit un prompt systeme (fiche +
personnalite + heuristiques) et le payload du tour courant, et renvoie
uniquement une decision au format JSON (section 5 de CLAUDE.md).

Ce module est le mecanisme generique d'appel, partage par tous les
personnages (dorn.py, mage.py, clerc.py, ...).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests
import truststore
from dotenv import load_dotenv

# Valide le TLS via le magasin de certificats de l'OS (Windows) plutot que le
# bundle certifi embarque : necessaire derriere un proxy d'entreprise qui
# fait de l'inspection TLS avec son propre certificat.
truststore.inject_into_ssl()

load_dotenv(Path(__file__).resolve().parent / ".env")


def _config() -> tuple[str, str]:
    api_key = os.environ.get("API_KEY")
    base_url = os.environ.get("BASE_URL")
    if not api_key:
        raise RuntimeError(
            "API_KEY manquante (a definir dans .env ou en variable d'environnement)."
        )
    if not base_url:
        raise RuntimeError(
            "BASE_URL manquante (a definir dans .env ou en variable d'environnement)."
        )
    return api_key, base_url.rstrip("/")


def _extraire_json(texte: str) -> dict:
    """Parse le contenu retourne par le modele, en tolerant les blocs ```json."""
    texte = texte.strip()
    if texte.startswith("```"):
        texte = texte.strip("`").strip()
        if texte.lower().startswith("json"):
            texte = texte[4:].strip()
    return json.loads(texte)


def appeler_agent(prompt_systeme: str, payload_tour: dict, *, model: str | None = None) -> dict:
    """Appelle l'agent avec le prompt systeme et le payload du tour courant.

    Retourne le JSON de decision de l'agent. Leve ValueError si la reponse
    n'est pas un JSON exploitable.
    """
    api_key, base_url = _config()
    modele = model or os.environ.get("MODEL", "gpt-4o-mini")

    reponse = requests.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": modele,
            "messages": [
                {"role": "system", "content": prompt_systeme},
                {"role": "user", "content": json.dumps(payload_tour, ensure_ascii=False)},
            ],
            "temperature": 0.7,
        },
        timeout=60,
    )
    reponse.raise_for_status()

    contenu = reponse.json()["choices"][0]["message"]["content"]
    try:
        return _extraire_json(contenu)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Reponse de l'agent non-JSON : {contenu!r}") from exc
