# Provenance du skill GEO

- Source : https://github.com/zubair-trabzada/geo-seo-claude (licence MIT, voir `LICENSE`)
- Version relue et installée : commit `989cae0` (5 octobre 2026)
- Installé le 4 décembre 2026, en copie fixe dans le dossier du projet (pas d'installation utilisateur, pas de mise à jour automatique).

## Ce qui a été installé

- Skill principal `geo` + 12 sous-skills : audit, brand-mentions, citability, compare, content, crawlers, llmstxt, platform-optimizer, report, report-pdf, schema, technical.
- 5 agents dans `.claude/agents/` (geo-ai-visibility, geo-content, geo-platform-analysis, geo-schema, geo-technical).
- 4 scripts Python (`fetch_page.py`, `citability_scorer.py`, `brand_scanner.py`, `llmstxt_generator.py`), modèles de schémas JSON-LD et modèles de rapport.

## Ce qui n'a PAS été installé, volontairement

- `geo-update` : mise à jour automatique depuis GitHub (code récupéré sans relecture).
- `geo-prospect`, `geo-proposal`, `scripts/crm_dashboard.py`, `scripts/webapp/` : outils de prospection commerciale et mini-CRM sans rapport avec le site.
- `white-label/`, `examples/`, `tests/`, `docs/`, `.github/`, scripts d'installation (`install*.sh`).

## Modifications apportées à la copie

- Chemins `~/.claude/skills/geo/...` remplacés par `.claude/skills/geo/...` (dossier du projet).
- Chemins `~/.geo-prospects/...` remplacés par `.geo-audits/...` (audits conservés dans le projet).
- Commandes `/geo prospect`, `/geo proposal`, `/geo update` retirées du tableau du skill principal.

## Dépendances Python (hors dépôt)

`pip install -r .claude/skills/geo/requirements.txt` (beautifulsoup4, requests, lxml, validators). Les scripts ne font que des requêtes HTTP GET en lecture ; aucun n'exécute de commande système.
