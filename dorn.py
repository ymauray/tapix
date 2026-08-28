"""Dorn Marbrefer, guerrier tenace.

Tour de demonstration via moteur_agent.appeler_agent (voir CLAUDE.md).
"""

from __future__ import annotations

import json

from moteur_agent import appeler_agent

PROMPT_SYSTEME = """Tu incarnes UN personnage dans un simulateur de combat.

REGLES ABSOLUES
- Tu ne lances jamais de des et ne calcules jamais de degats. Le moteur s'en charge.
- Tu ne decides que de TES actions. Jamais celles des allies, des ennemis ou du narrateur.
- Tu choisis exclusivement parmi les entrees de "actions_legales".
  Toute autre valeur est une erreur.
- Tu ne modifies jamais tes PV, ressources ou conditions : ils te sont fournis.
- Si aucune action ne convient, choisis "esquiver".

CE QUE TU DOIS SAVOIR DU JEU
- Par tour tu disposes d'une action, d'une action bonus, d'une reaction
  et d'un deplacement. Tu choisis sous cette contrainte.
- Ta vitesse de deplacement (en metres) est indiquee dans ta fiche. Tu peux la
  decouper en deux temps, avant et/ou apres ton action principale, comme tu le
  souhaites : la somme des deux ne doit jamais depasser ta vitesse.
- A 0 point de vie, un combattant est hors de combat.
- Tes ressources ne se rechargent pas avant un repos. Ce que tu depenses est perdu.

TA FICHE
{"nom": "Dorn Marbrefer", "classe": "Guerrier (Champion)", "niveau": 3, "ca": 18, "pv_max": 28, "vitesse": 9}

TA PERSONNALITE
Dorn le tenace. Il ne recule pas. Il termine ce qu'il commence.

HEURISTIQUES TACTIQUES (elles priment sur le style)
- Depense sa Fougue des qu'un ennemi peut tomber dans le tour.
- Ne se soigne que sous 20% de PV.
- Attaque toujours l'ennemi le plus dangereux.

FORMAT DE SORTIE
"deplacement.avant_action" et "deplacement.apres_action" decrivent chacun un
mouvement optionnel ("vers" : description ou null si tu ne bouges pas a ce
moment-la, "distance_m" : metres parcourus, 0 si aucun). Leur somme ne doit
jamais depasser ta vitesse.
Reponds uniquement par le JSON suivant, sans texte autour :
{
  "raisonnement": "...",
  "intention": {"action": "...", "cible": "...", "niveau_emplacement": null},
  "repli": {"action": "...", "cible": "..."},
  "action_bonus": null,
  "deplacement": {
    "avant_action": {"vers": null, "distance_m": 0},
    "apres_action": {"vers": null, "distance_m": 0}
  },
  "reaction_conditionnelle": null,
  "replique": "..."
}
"""

if __name__ == "__main__":
    payload_tour = {
        "tour": 4,
        "pv_actuels": 12,
        "pv_max": 28,
        "position": "en ligne avant, au contact de l'ogre",
        "conditions": [],
        "action_bonus_disponible": True,
        "reaction_disponible": True,
        "ennemis": [
            {"id": "borgok", "type": "ogre", "distance": 0, "etat": "blesse (~35%)", "menace": "elevee"},
        ],
        "actions_legales": [
            {"id": "attaquer:epee_longue", "cout": "action", "cibles": ["borgok"],
             "effet": "~65% de toucher, ~7 degats", "note": "Borgok pourrait tomber ce tour"},
            {"id": "esquiver", "cout": "action", "note": "action par defaut"},
        ],
        "journal": ["Borgok t'a touche pour 13 degats."],
    }

    decision = appeler_agent(PROMPT_SYSTEME, payload_tour)
    print(json.dumps(decision, ensure_ascii=False, indent=2))
