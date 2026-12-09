# Scanideal.com

Site vitrine B2B de Scanideal SARL, agent commercial en France de sept maisons danoises de mobilier et luminaires (Fredericia, Naver Collection, Loca, CPH Lighting, VIA Copenhagen, Rye Sleep, Savir Design). Hébergé sur Netlify, publié depuis `main`. Langue principale : français (anglais en option).

## Structure
- `Scanideal v2.dc.html` : application du catalogue (accueil, catalogue, marques, contact…). Le HTML est rendu côté navigateur.
- `marques/`, `catalogue/`, `contact/`, `mentions-legales/`, `llms.txt` : fichiers générés par `python3 tools/gen-marques.py` (à relancer après toute modification des marques ou produits ; régénère aussi `sitemap.xml`).
- `marques/<marque>/<produit>/` : une page statique par pièce du catalogue (275), générée par `tools/gen-marques.py` à partir des données de `Scanideal v2.dc.html` (nom, designer, description, dimensions, matières, finitions, photos) avec données structurées `Product` (sans `offers` : pas de prix publiés). Les liens des nouveautés et pièces choisies du bloc pré-rendu de l'accueil pointent vers ces pages (relancer `node tools/prerender-home.js` après `gen-marques.py`).
- `netlify/functions/newsletter.js` : fonction Netlify qui enregistre les inscriptions à la newsletter dans une table Airtable (le formulaire du pied de page l'appelle en premier ; si elle échoue, il se replie sur Netlify Forms, donc aucune inscription n'est perdue). Variables d'environnement à définir dans Netlify : `AIRTABLE_TOKEN`, `AIRTABLE_BASE_ID`, `AIRTABLE_TABLE` (optionnelles : `AIRTABLE_FIELD_EMAIL`, `AIRTABLE_FIELD_SOURCE`, `AIRTABLE_FIELD_DATE`, `AIRTABLE_FIELD_CONSENT`). Ne jamais écrire le jeton dans le code. Tests : `node tools/test-newsletter.js`.
- `netlify/functions/contact.js` : même principe pour le formulaire de la page Contact (écrit chaque demande dans une table Airtable de la même base, colonnes Nom, Email, Société, Profil, Message, Date, Statut, Origine ; repli sur Netlify Forms si la fonction échoue). Variable supplémentaire : `AIRTABLE_TABLE_CONTACT` (avec `AIRTABLE_TOKEN` et `AIRTABLE_BASE_ID`). Tests : `node tools/test-contact.js`.
- `netlify/functions/delais.js` : bouton « Délais Naver Collection (approximatifs) » de la page marque Naver Collection (saisie d'un e-mail, puis téléchargement d'un PDF généré à la volée). Lit la table Airtable des délais (colonnes `Fabricant`, `Série`, `Désignation FR`, `Designation EN`, `Expédition` ; GM = date d'expédition, AK = lundi de la semaine d'expédition ; livraison estimée = expédition + 1 à 2 semaines) : mettre à jour la table suffit, aucun déploiement. Variables : `AIRTABLE_TABLE_DELAIS` (table des délais) et, facultative, `AIRTABLE_TABLE_DELAIS_DEMANDES` (enregistre l'e-mail demandeur : Email, Date, Langue, Origine, Statut). La bibliothèque PDF `netlify/functions-lib/pdf-lib.min.js` est copiée dans le dépôt (MIT, pas d'`npm install` sur Netlify). Données de départ à importer : `tools/delais-naver.csv`. Tests : `node tools/test-delais.js`.
- Mise à jour des délais depuis les PDF fabricants : `python3 tools/extract-delais.py FICHIER.pdf > sortie.csv` (détecte Aksel Kjersgaard ou Gramrode, reprend les désignations de `tools/delais-naver.csv`, signale les séries inconnues « A TRADUIRE » et les coquilles d'année), puis `python3 tools/sync-delais.py sortie.csv --base appXXXX --table tblYYYY [--appliquer]` (compare avec Airtable, ne change que les différences, garde-fous). Les PDF sont des liens Mailchimp (`us.list-manage.com` puis `mcusercontent.com`) dans les mails « Delivery schedule » (nv@gramrode.dk, ak@ak.dk), pas des pièces jointes. Tests : `python3 tools/test-sync-delais.py`. `/tools/*` et `/CLAUDE.md` sont bloqués (404) dans `netlify.toml`.
- `tools/dates-pages.json` : dates de dernière modification de chaque page (`dateModified` dans le JSON-LD et `lastmod` du sitemap). Mises à jour automatiquement par `tools/gen-marques.py` : une date ne change que si le contenu de la page change. Ne pas la modifier à la main.
- Bloc `#prerender` dans `Scanideal v2.dc.html` (entre les repères `PRERENDER:START` et `PRERENDER:END`) : contenu de l'accueil en HTML simple pour les lecteurs sans JavaScript, masqué pour les visiteurs avec JavaScript. Généré par `node tools/prerender-home.js` (après `python3 tools/gen-marques.py`, nécessite `npm i playwright`) ; à relancer quand le contenu de l'accueil change (marques, nouveautés, pièces choisies, articles, FAQ). Ne pas le modifier à la main.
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
- `robots.txt` autorise tous les robots, `sitemap.xml` est déclaré. `llms.txt` (guide pour les moteurs d'IA) est généré à la racine par `tools/gen-marques.py`, avec les pages et le sitemap.
- Le site ne publie pas de tarifs (prix et délais sur demande).

## Audit SEO / GEO / AEO avec rapport Word et PDF (skill `seo-geo-aeo`)
Le skill `seo-geo-aeo` (voir `.claude/skills/seo-geo-aeo/PROVENANCE.md`) audite un site et produit un rapport `.docx` et `.pdf` dans `audits-seo/`, via `python3 tools/audit_report.py` (dépendance : `pip install python-docx`, PDF via LibreOffice). Il se déclenche sur « audite mon site », « check my SEO »… et pose d'abord la question Rapide ou Complet (à ne pas reposer si l'utilisateur a déjà choisi). Rédiger le rapport en français.

Quel skill utiliser :
- `seo-geo-aeo` : audit global + rapport prêt à envoyer (scores SEO, GEO, AEO).
- `geo` et ses sous-commandes : analyses ciblées pour les moteurs d'IA (crawlers, schema, citabilité, `llms.txt`, mentions de marque).
