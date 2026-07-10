# benchmark-azure

Script de collecte de logs de latence/disponibilité sur les déploiements Azure OpenAI (régions `sweeden` et `francecentral`), pour diagnostiquer une instabilité (timeouts, latence variable) observée dans le temps.

## Setup

```bash
uv sync
cp .env.example .env
# éditer .env et renseigner AZURE_KEY_SWEEDEN et AZURE_KEY_FRANCECENTRAL
```

## Exécution manuelle

```bash
uv run python benchmark.py
```

Chaque exécution effectue, pour chaque modèle des 2 régions listées dans `models.json` : 5 appels avec un prompt court ("dis ok") et 5 appels avec un prompt long ("pourquoi le ciel est bleu en 5 phrases"). Les résultats sont ajoutés à `logs/benchmark.log`.

## Installation en cron (toutes les 15 minutes)

```bash
crontab -e
```

Ajouter la ligne (remplacer `/path/to/benchmark-azure` par le chemin réel) :

```cron
*/15 * * * * cd /path/to/benchmark-azure && uv run python benchmark.py >> logs/cron.log 2>&1
```

## Format des logs

```text
2026-07-10 09:58:34,159 region=francecentral model=Kimi-K2.6 prompt=short latency_ms=1759.2 status=ok
2026-07-10 09:59:12,946 region=francecentral model=Phi-4-mini-instruct prompt=long latency_ms=30155.0 status=error error=Read timed out.
```

## Tests

```bash
uv run pytest -v
```
