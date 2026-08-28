# Simulateur de combat D&D piloté par agents — spécification

Document de référence pour l'implémentation. À déposer à la racine du projet
ou dans `docs/`. Si vous utilisez Claude Code, référencez-le depuis `CLAUDE.md`.

---

## 1. Principe directeur

**Le moteur détient la vérité. L'agent ne produit qu'une intention.**

Un LLM à qui l'on demande simultanément d'incarner un personnage, de suivre ses
PV, de décompter ses ressources et de lancer les dés dérive en quelques tours :
il oublie une dépense, invente un sort, se soigne opportunément. La séparation
est donc stricte et non négociable.

| Responsabilité | Moteur (Python) | Agent (LLM) |
|---|:---:|:---:|
| État des combattants (PV, ressources, conditions) | ✅ | ❌ |
| Calcul des actions légales | ✅ | ❌ |
| Jets de dés, application des dégâts | ✅ | ❌ |
| Choix de l'action et de la cible | ❌ | ✅ |
| Répliques et cohérence de caractère | ❌ | ✅ |

Corollaire important : **l'agent est sans état**. Aucun historique de
conversation n'est maintenu entre les tours. Chaque appel est indépendant,
composé du prompt système (fiche + personnalité) et du payload de situation.
C'est moins cher, plus fiable, et un tour peut être rejoué à l'identique pour
déboguer.

---

## 2. Les quatre couches

1. **Règles du simulateur** — invariantes, dans le prompt système.
2. **Fiche de personnage** — statique, en JSON, dans le prompt système.
3. **État du tour** — dynamique, injecté à chaque appel.
4. **Personnalité + heuristiques** — statique, dans le prompt système.

---

## 3. Schéma — fiche de personnage

Statique pour toute la durée du combat. Générable depuis votre base de données.

```json
{
  "nom": "Dorn Marbrefer",
  "classe": "Guerrier (Champion)",
  "niveau": 3,
  "ca": 18,
  "pv_max": 28,
  "vitesse": 9,
  "caracs": {"FOR": 16, "DEX": 12, "CON": 15, "INT": 10, "SAG": 12, "CHA": 8},
  "bonus_maitrise": 2,
  "jets_sauvegarde_maitrises": ["FOR", "CON"],

  "attaques": [
    {"nom": "epee_longue", "portee": "corps a corps",
     "touche": 5, "degats": "1d8+3 tranchant"},
    {"nom": "javeline", "portee": 9,
     "touche": 5, "degats": "1d6+3 perforant"}
  ],

  "sorts_connus": [],

  "ressources": [
    {"nom": "second_souffle", "cout": "action bonus",
     "effet": "recupere 1d10+3 PV", "restant": 1, "recharge": "repos court"},
    {"nom": "fougue", "cout": "gratuit",
     "effet": "une action supplementaire ce tour",
     "restant": 1, "recharge": "repos court"}
  ],

  "reaction_permanente": {
    "nom": "protection",
    "declencheur": "un ennemi attaque un allie situe a 1,5m de moi",
    "effet": "l'attaquant subit un desavantage"
  }
}
```

Pour un lanceur de sorts, remplir `sorts_connus` :

```json
"sorts_connus": [
  {"nom": "projectile_magique", "niveau": 1, "action": "action", "portee": 36,
   "effet": "3 projectiles, 1d4+1 force chacun, touche automatiquement"},
  {"nom": "bouclier", "niveau": 1, "action": "reaction",
   "declencheur": "quand je suis touche par une attaque",
   "effet": "+5 CA jusqu'au debut de mon prochain tour"},
  {"nom": "boule_de_feu", "niveau": 3, "action": "action", "portee": 45,
   "effet": "8d6 feu, sphere 6m, JS DEX DD 16 pour moitie",
   "concentration": false}
]
```

---

## 4. Schéma — payload de tour

Construit par le moteur à chaque tour. **C'est la pièce centrale du système.**

```json
{
  "tour": 4,
  "pv_actuels": 12,
  "pv_max": 28,
  "position": "en ligne avant, au contact de l'ogre",
  "conditions": [],
  "concentration": null,
  "action_bonus_disponible": true,
  "reaction_disponible": true,

  "allies": [
    {"nom": "Selene", "role": "lanceur de sorts fragile", "pv": "9/32",
     "distance": 1.5, "menacee_par": ["gob_2"]},
    {"nom": "Kess", "pv": "22/30", "distance": 6}
  ],

  "ennemis": [
    {"id": "ogre", "distance": 0, "etat": "blesse (~35%)", "menace": "elevee",
     "note": "frappe fort, te vise depuis 2 tours"},
    {"id": "gob_2", "distance": 4.5, "etat": "intact", "menace": "faible",
     "note": "s'approche de Selene"}
  ],

  "actions_legales": [
    {"id": "attaquer:epee_longue", "cout": "action", "cibles": ["ogre"],
     "effet": "~65% de toucher, ~7 degats",
     "note": "l'ogre pourrait tomber ce tour"},

    {"id": "fougue", "cout": "gratuit", "restant": 1,
     "effet": "une seconde attaque ce tour",
     "note": "irrecuperable avant un repos court"},

    {"id": "second_souffle", "cout": "action bonus", "restant": 1,
     "effet": "recupere ~8 PV",
     "note": "une attaque de l'ogre inflige ~11 degats : tu peux tomber au prochain tour"},

    {"id": "se_deplacer:vers_gob_2", "cout": "deplacement",
     "note": "eloigne Selene de ta protection ; provoque une attaque d'opportunite"},

    {"id": "se_desengager", "cout": "action",
     "note": "te sort du corps a corps sans risque, mais tu n'attaques pas"}
  ],

  "journal": [
    "L'ogre t'a touche pour 13 degats.",
    "Selene est tombee a 9 PV."
  ]
}
```

### Règles de construction du payload

- **N'exposez que les options réellement disponibles.** Un sort sans emplacement
  restant, une ressource épuisée, une cible hors de portée n'apparaissent pas.
  C'est ce filtrage qui rend la triche impossible.
- **Annotez en conséquences, pas en mécanique.** « ~65% de toucher, ~7 dégâts »
  et non « CA 15, +5 au toucher, 1d8+3 ». L'agent n'a pas besoin de connaître
  les règles de résolution.
- **`journal` : 2 à 3 lignes maximum**, en texte brut. Sans lui, le personnage
  n'a aucune mémoire tactique. Avec plus, le payload gonfle inutilement.
- **Fournissez des dimensions non commensurables** : dégâts estimés, risque,
  coût en ressource, effet sur les alliés, opportunité perdue. Si vous ne
  donnez qu'un chiffre de dégâts, l'agent devient un `argmax` et la
  personnalité ne sert plus à rien.

---

## 5. Schéma — sortie de l'agent

```json
{
  "raisonnement": "L'ogre est presque a terre et me tuera au prochain tour. Le finir maintenant vaut mieux que me soigner.",
  "intention": {
    "action": "attaquer:epee_longue",
    "cible": "ogre",
    "niveau_emplacement": null
  },
  "repli": {
    "action": "attaquer:epee_longue",
    "cible": "ennemi_le_plus_proche"
  },
  "action_bonus": null,
  "deplacement": null,
  "reaction_conditionnelle": {
    "declencheur": "un ennemi attaque Selene",
    "action": "protection"
  },
  "replique": "Reste derriere moi, sorciere."
}
```

- `raisonnement` **avant** `intention` : le forcer à analyser avant de décider
  améliore nettement la qualité tactique. Limiter à deux phrases.
- `repli` : indispensable en résolution simultanée (§7), utile partout ailleurs.
  Il règle la quasi-totalité des intentions invalidées sans second appel.
- `reaction_conditionnelle` : ordre permanent pré-déclaré, plus fidèle à l'idée
  d'un réflexe qu'une délibération à froid.

---

## 6. Prompt système — gabarit

```
Tu incarnes UN personnage dans un simulateur de combat.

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
- A 0 point de vie, un combattant est hors de combat.
- Tes ressources ne se rechargent pas avant un repos. Ce que tu depenses est perdu.
- Tu ne peux maintenir qu'un seul effet de concentration a la fois ;
  en lancer un second annule le premier.
- [une ligne par condition presente dans l'etat courant]

TA FICHE
<json fiche>

TA PERSONNALITE
<2 a 4 phrases de caractere>

HEURISTIQUES TACTIQUES (elles priment sur le style)
- <regle chiffree>
- <regle chiffree>
- <regle chiffree>

FORMAT DE SORTIE
Reponds uniquement par le JSON suivant, sans texte autour :
<schema §5>

EXEMPLES
<2 ou 3 tours reussis, dont un ou le personnage est en difficulte>
```

### Sur la personnalité

Traduisez-la en règles chiffrées, sinon elle reste décorative. « Courageux » ne
produit rien d'exploitable ; « ne fuit jamais tant qu'un allié est conscient »
guide réellement le choix.

La personnalité pure gouverne `replique`. Les heuristiques gouvernent
`intention`. **Précisez laquelle l'emporte en cas de conflit**, sans quoi vous
obtiendrez des suicides tactiques au nom du panache.

Exemple de deux tempéraments sur la même fiche :

```
Dorn le tenace — Il ne recule pas. Il termine ce qu'il commence.
- Depense sa Fougue des qu'un ennemi peut tomber dans le tour.
- Ne se soigne que sous 20% de PV.
- Attaque toujours l'ennemi le plus dangereux.
```

```
Dorn le gardien — Sa charge, c'est Selene. Le reste est secondaire.
- Reste a portee de protection d'un allie sous 50% de PV.
- Garde sa Fougue pour un tour ou un allie est en danger de mort.
- Se soigne des qu'une seule attaque ennemie peut le mettre a terre.
```

---

## 7. Boucle de résolution

### Variante A — initiative classique

```
tant que le combat n'est pas fini :
    pour chaque combattant dans l'ordre d'initiative :
        si PNJ simple      -> IA scriptee
        si personnage      -> construire le payload
                              appeler l'agent
                              valider la reponse
        resoudre : des, degats, ressources, conditions
        journaliser
    verifier les conditions de fin
```

### Variante B — résolution simultanée (façon Diplomacy)

Les prompts sont identiques. Seul le moteur change.

```
tant que le combat n'est pas fini :
    collecter TOUTES les intentions en parallele (asyncio.gather)
    resoudre les deplacements       (avec regle de collision)
    resoudre les jets d'attaque et de sauvegarde
    appliquer les degats SIMULTANEMENT
    appliquer morts et conditions en fin de round
```

**Avantages** : un seul aller-retour réseau pour tous les agents ; symétrie de
l'information (personne ne bénéficie de voir jouer les autres avant lui).

**Conséquences de jeu** : les échanges mutuellement fatals deviennent possibles ;
le tir concentré peut gaspiller des attaques sur une cible déjà morte ; soigner
un agonisant devient un pari.

**Contrepartie** : tout ce qui réagit à un événement déjà survenu — contresort,
attaque d'opportunité, relever un allié tombé — demande une règle maison.
Décidez tôt si vous simulez la 5e fidèlement ou si vous construisez votre propre
système qui lui emprunte ses fiches. Les mélanger à moitié produit des
incohérences pénibles.

**Compromis courant** : simultané pour déplacements et attaques, puis une courte
phase de réactions résolue après coup dans l'ordre des jets de Dextérité.

---

## 8. Validation de la sortie

```python
def valider(reponse: dict, actions_legales: list[dict]) -> str | None:
    """Retourne None si valide, sinon un message d'erreur pour la relance."""
    ids = {a["id"] for a in actions_legales}
    intention = reponse.get("intention", {})
    if intention.get("action") not in ids:
        return f"'{intention.get('action')}' n'est pas dans actions_legales."
    # verifier la cible, le cout, l'emplacement de sort...
    return None
```

En cas d'échec, relancez **une fois** avec le message d'erreur ajouté au
payload. Un seul retry suffit dans la quasi-totalité des cas. Au second échec,
appliquez le `repli`, ou à défaut l'action par défaut (`esquiver`).

---

## 9. Narration

Si vous voulez de la prose, faites-en un **appel séparé** : le moteur résout
mécaniquement, puis un second agent transforme le résultat chiffré en récit.
Mélanger décision et narration dans le même appel dégrade les deux.

---

## 10. Tests de qualité

**Test de la fiche renommée.** Remplacez « boule de feu » par « éruption »,
« points de vie » par « vigueur ». Si l'agent joue toujours aussi bien, votre
payload est autosuffisant. Si ses performances s'effondrent, il s'appuyait sur
ses souvenirs d'entraînement de la 5e — et vous ne contrôlez pas ce sur quoi il
s'appuie. C'est critique dès que vous introduisez une règle maison.

**Test des deux tempéraments.** Passez le même état à deux personnalités
différentes, cinq fois chacune. Si les décisions ne se séparent pas nettement,
c'est que les options du payload n'étaient pas réellement en tension : vous
avez pré-calculé au point qu'il n'y a plus de choix.

**Test du déterminisme.** Un même payload rejoué doit produire des décisions
cohérentes. Une forte variance signale un payload ambigu ou des heuristiques
contradictoires.

---

## 11. Quand l'agent ne se justifie pas

Au niveau 1-2, un guerrier n'a ni ressource ni sort : seuls le choix de cible et
le placement restent. Un `argmax` sur la menace ferait aussi bien, pour un coût
nul.

L'agent reste justifié si le simulateur a une dimension narrative — répliques,
cohérence de caractère d'un combat à l'autre, gestion souple des situations non
anticipées par le code (un allié qui supplie, un ennemi qui se rend, un pont qui
s'effondre). S'il est purement mécanique, scriptez les bas niveaux.