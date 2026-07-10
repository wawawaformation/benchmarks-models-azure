# Benchmark de stabilité des déploiements Azure AI

## Contexte et objectif

Impression d'instabilité sur les déploiements Azure AI (timeouts, latence variable) observée sur des tests ponctuels. Exemple de comportement déjà constaté :

```
2026-07-10 09:59:12,946 model=Phi-4-mini-instruct latency_ms=30155.0 status=error error=HTTPSConnectionPool(host='dlegrandext-6309-resource.openai.azure.com', port=443): Read timed out. (read timeout=30.0)
```

Objectif : collecter des logs de latence/disponibilité en continu pendant 4 jours, sur tous les modèles des 2 régions Azure configurées, afin de fournir un rapport factuel à la SI (Système d'Information).

## Architecture

Un script Python unique (`benchmark.py`), exécuté par **cron toutes les 15 minutes** pendant 4 jours. Chaque exécution est indépendante (one-shot) :

1. Charge `models.json` (endpoints + liste de modèles par région, sans secrets) et `.env` (clés API par région).
2. Pour chaque région × chaque modèle : effectue **5 appels avec un prompt court** ("dis ok") et **5 appels avec un prompt long** ("pourquoi le ciel est bleu en 5 phrases").
3. Chaque appel est une requête HTTP brute (`requests`, pas de SDK) vers l'endpoint de completion Azure, avec un **timeout de lecture de 30 secondes**.
4. Chaque résultat (succès ou échec) est loggé en une ligne append dans `logs/benchmark.log`.

Choix de fréquence (15 min) : compromis entre résolution temporelle et volume d'appels. Sur 4 jours, 8 modèles, 5 appels × 2 prompts : ~30 700 appels au total, contre ~92 000 à 5 min (risque de rate-limiting Azure et de charge artificielle faussant le diagnostic).

Pas de SDK Azure (ni `azure-ai-inference`, ni `openai`) : appels HTTP bruts pour un test ciblé, contrôle total du timeout, cohérent avec le comportement déjà observé dans l'exemple de log fourni.

Pas de retry automatique : chaque échec est une donnée de diagnostic en soi, pas une erreur transitoire à masquer.

## Composants

### `models.json` (versionné, sans secrets)

Structure actuelle conservée, clés API retirées, typo `andpoint` corrigée en `endpoint` :

```json
{
  "sweeden": {
    "endpoint": "https://dlegrandext-4532-resource.services.ai.azure.com/api/projects/dlegrandext-4532",
    "models": ["claude-opus-4-7", "DeepSeek-V4-Pro"]
  },
  "francecentral": {
    "endpoint": "https://dlegrandext-6309-resource.services.ai.azure.com/api/projects/dlegrandext-6309",
    "models": ["gpt-5.4-nano", "gpt-5.4-mini", "gpt-5.4", "DeepSeek-V3.2", "Phi-4-mini-instruct", "Kimi-K2.6"]
  }
}
```

### `.env` (non versionné, dans `.gitignore`)

```
AZURE_KEY_SWEEDEN=...
AZURE_KEY_FRANCECENTRAL=...
```

### `benchmark.py`

Logique d'appel et de logging :

- Charge la config (`models.json` + `.env`).
- Construit l'URL de completion Azure pour chaque `(région, modèle)`.
- Boucle sur les 2 régions × tous les modèles × 2 prompts (court/long) × 5 répétitions.
- Pour chaque appel : POST HTTP, mesure de la latence, écriture d'une ligne de log.
- Chaque appel est indépendant (try/except individuel) — l'échec d'un appel n'interrompt pas les suivants.

### `logs/benchmark.log`

Une ligne par appel, format texte (aligné sur l'exemple fourni, étendu avec `region` et `prompt`) :

```
2026-07-10 09:58:34,159 region=francecentral model=Kimi-K2.6 prompt=short latency_ms=1759.2 status=ok
2026-07-10 09:59:12,946 region=francecentral model=Phi-4-mini-instruct prompt=long latency_ms=30155.0 status=error error=Read timed out.
```

### Cron (installation manuelle, documentée dans le README)

```
*/15 * * * * cd /path/to/benchmark-azure && uv run python benchmark.py >> logs/cron.log 2>&1
```

L'utilisateur installe lui-même cette entrée sur son serveur ; ce projet ne modifie pas la crontab système.

### Gestion des dépendances

Projet **uv classique** (`pyproject.toml`), exécuté via `uv run python benchmark.py`.

## Gestion d'erreurs

- **Timeout de lecture (30s)** : capturé → `status=error error=Read timed out.`
- **Erreur de connexion** (DNS, endpoint injoignable) : capturée → `status=error error=<message>`
- **Erreur HTTP** (4xx/5xx — quota, clé invalide, etc.) : capturée → `status=error error=HTTP <code>: <corps tronqué>`
- Un échec sur un appel n'affecte pas les autres appels du même run (try/except par appel).
- Une erreur de configuration globale (ex: `.env` manquant, clé absente) fait échouer le script explicitement en stderr — capturé par `cron.log`.

## Tests

Tests ciblés, sans mock des appels HTTP réels :

- Parsing de `models.json` : structure correcte, régions et modèles bien extraits.
- Formatage d'une ligne de log : respecte le format `timestamp region=... model=... prompt=... latency_ms=... status=...`.

Pas de suite de tests exhaustive : script d'instrumentation à durée de vie courte (~4 jours), pas un composant durable du produit. Vérification complémentaire par exécution manuelle et inspection visuelle des logs produits.

## Sécurité / gestion des secrets

- `models.json` versionné mais **sans** les clés API.
- Clés API dans `.env`, exclu du versioning (`.gitignore` : `.env`, et compatibilité Docker pour déploiement futur sur serveur).
- `git init` à effectuer sur ce projet.
