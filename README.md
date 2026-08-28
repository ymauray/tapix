# Simulateur de combat D&D piloté par agents

Implémentation en cours de la spécification décrite dans [`CLAUDE.md`](./CLAUDE.md)
(document de référence complet — architecture, schémas JSON, prompt système,
boucle de résolution, validation, tests de qualité). Ce README documente
**l'état actuel de l'implémentation**, pas la spec elle-même.

## État actuel

Ce qui existe aujourd'hui est le brique de base de la couche 4 de la spec :
**un appel LLM sans état, par personnage, qui renvoie une décision JSON**.
Il n'y a pas encore de moteur de combat (pas de boucle de tours, pas de PV
réels qui évoluent, pas de validation de la sortie, pas de narration séparée).
Chaque script se contente de simuler un seul tour avec un payload d'exemple
codé en dur, pour vérifier que le prompt système + payload produisent une
décision cohérente avec la fiche et la personnalité du personnage.

Fait :
- Appel générique à un fournisseur LLM compatible OpenAI (`moteur_agent.py`).
- Trois personnages jouables avec fiche + personnalité + heuristiques + un
  tour de démo (`dorn.py`, `selene.py`, `aldric.py`).
- Règle de déplacement (vitesse en mètres, découpable avant/après l'action
  principale) intégrée au prompt système et au schéma de sortie.

Pas fait (voir `CLAUDE.md` pour la spec de chaque point) :
- §7 — Boucle de résolution (moteur de tours, variante A ou B).
- §8 — Validation de la sortie de l'agent contre `actions_legales` + retry.
- §9 — Narration en appel séparé.
- PNJ simples pilotés par IA scriptée (pas par un LLM).
- Tests de qualité §10 (fiche renommée, deux tempéraments, déterminisme).

## Arborescence

```
CLAUDE.md          spec complète du projet (source de vérité pour l'architecture)
README.md          ce fichier — état d'avancement et guide de reprise
moteur_agent.py    mécanisme générique d'appel à l'agent (appeler_agent()) :
                    lit API_KEY/BASE_URL/MODEL, appelle /chat/completions,
                    parse la réponse JSON. Ne contient aucune logique de
                    personnage — importé par les trois fichiers ci-dessous.
dorn.py             Dorn Marbrefer — guerrier tenace (pas de sorts, ressources
                    de guerrier). Lance un tour de démo si exécuté directement.
selene.py           Selene — magicienne prudente (cantrips gratuits + sorts
                    niveau 1 à emplacements limités). Idem.
aldric.py           Aldric Coeurpur — clerc soigneur (priorise le soin sous
                    30% PV). Idem.
requirements.txt    dépendances Python (requests, python-dotenv, truststore)
.env.example        gabarit de config (API_KEY, BASE_URL, MODEL)
.env                config réelle, non versionnée — à créer soi-même
venv/               environnement virtuel Python local
```

Chaque fichier personnage (`dorn.py`, `selene.py`, `aldric.py`) est
autonome : il contient son `PROMPT_SYSTEME` (règles + fiche JSON +
personnalité + heuristiques + format de sortie attendu) et, dans son bloc
`if __name__ == "__main__"`, un `payload_tour` d'exemple envoyé à
`appeler_agent()`. C'est le patron à suivre pour ajouter un nouveau
personnage.

## Installation

```bash
cd venv/Scripts && ./python.exe -m pip install -r ../../requirements.txt
```

ou, une fois le venv activé (`source venv/Scripts/activate`) :

```bash
pip install -r requirements.txt
```

Puis copier `.env.example` vers `.env` et renseigner :

```
API_KEY=...
BASE_URL=https://.../v1     # endpoint compatible OpenAI, sans /chat/completions
MODEL=...                   # nom du modele chez ce fournisseur
```

## Lancer un personnage

```bash
./venv/Scripts/python.exe dorn.py
./venv/Scripts/python.exe selene.py
./venv/Scripts/python.exe aldric.py
```

Chaque commande affiche la décision JSON de l'agent pour le tour de démo
codé dans le fichier (raisonnement, intention, repli, déplacement,
réaction conditionnelle, réplique — voir §5 de `CLAUDE.md`).

## Particularités d'environnement à connaître

- **Python 3.15.0b1 (bêta)** dans `venv/` : peu de paquets ont des wheels
  précompilés pour cette version. Le SDK officiel `openai` a été écarté au
  profit d'un appel HTTP direct via `requests`, car sa dépendance `jiter`
  (Rust) tente de se compiler depuis les sources et échoue dans cet
  environnement — voir point suivant.
- **Proxy d'entreprise à certificat auto-signé** : bloque toute validation
  TLS standard (`certifi`), aussi bien pour `pip install` de paquets compilés
  que pour les appels HTTP runtime. Résolu pour le runtime via le paquet
  `truststore`, activé en tête de `moteur_agent.py`
  (`truststore.inject_into_ssl()`), qui fait valider les certificats par le
  magasin Windows au lieu du bundle `certifi` embarqué. Si un futur
  `pip install` d'un paquet à compiler échoue avec une erreur
  `CERTIFICATE_VERIFY_FAILED`, c'est le même problème : privilégier un
  paquet pur Python (wheel déjà compilée) plutôt que de contourner la
  vérification TLS.

## Prochaines étapes suggérées

Dans l'ordre où la spec les introduit :
1. §8 Validation — fonction qui vérifie que `intention.action` appartient à
   `actions_legales` du payload, avec un retry en cas d'échec.
2. §7 Moteur de tours — remplacer les `payload_tour` codés en dur par un
   état de combat réel (PV, ressources, positions) et une boucle qui
   construit le payload, appelle l'agent, résout l'action, journalise.
3. PNJ scriptés (Borgok, Skreek) — pas besoin de LLM pour eux, une IA
   simple (`argmax` sur la menace, cf. §11) suffit.
4. §9 Narration — appel séparé optionnel pour transformer le résultat
   mécanique en prose.
