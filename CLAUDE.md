# Scanideal.com

Site vitrine B2B de Scanideal SARL, agent commercial en France de sept maisons danoises de mobilier et luminaires (Fredericia, Naver Collection, Loca, CPH Lighting, VIA Copenhagen, Rye Sleep, Savir Design). Hébergé sur Netlify, publié depuis `main`. Langue principale : français (anglais en option).

## Structure
- `Scanideal v2.dc.html` : application du catalogue (accueil, catalogue, marques, contact…). Le HTML est rendu côté navigateur.
- `marques/`, `catalogue/`, `contact/`, `mentions-legales/` : pages statiques générées par `python3 tools/gen-marques.py` (à relancer après toute modification des marques ou produits ; régénère aussi `sitemap.xml`).
- `netlify.toml` : redirection de l'accueil et en-têtes de sécurité (CSP, etc.).
- `fonts/`, `vendor/` : polices et bibliothèques auto-hébergées.

## Visibilité dans les moteurs d'IA (skill GEO)
Le skill `geo` (voir `.claude/skills/geo/PROVENANCE.md`) analyse la visibilité du site pour ChatGPT, Perplexity, Gemini et Google AI Overviews. Par défaut, l'URL à analyser est `https://scanideal.com`.

- `/geo quick https://scanideal.com` : instantané rapide
- `/geo audit https://scanideal.com` : audit complet
- `/geo crawlers`, `/geo schema`, `/geo citability <url>`, `/geo llmstxt` : audits ciblés
- `/geo compare scanideal.com` : évolution entre deux audits (audits enregistrés dans `.geo-audits/audits/`)

Dépendances des scripts : `pip install -r .claude/skills/geo/requirements.txt`.

Particularités à connaître pour interpréter les résultats :
- L'accueil est une application JavaScript ; les pages `/marques/<marque>/`, `/catalogue/`, `/contact/` et `/mentions-legales/` sont du HTML statique lisible sans JavaScript.
- Le site expose déjà des données structurées JSON-LD (Organization, WebSite, FAQPage, Brand, CollectionPage, ContactPage, BreadcrumbList).
- `robots.txt` autorise tous les robots, `sitemap.xml` est déclaré. Il n'y a pas encore de `llms.txt`.
- Le site ne publie pas de tarifs (prix et délais sur demande).
