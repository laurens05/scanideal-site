# Provenance du skill seo-geo-aeo

- Source : https://github.com/SNLabat/SEO-GEO-AEO-Skill (auteur : Alex Labat)
- Version installée : commit `a2c8769` (13 mars 2026), vérifiée identique à la version amont le 4 décembre 2026.
- Installation en copie fixe dans le projet, sans mise à jour automatique.

## Modification apportée à la copie

Dans `SKILL.md`, la partie « Setup / Generate the DOCX / Validate / Convert to PDF / Deliver » de l'étape 5 (chemins `/sessions/...`, script Node `docx`, `validate.py`, `soffice.py`, absents ici) a été remplacée par la procédure du projet : fichier JSON dans `audits-seo/`, puis `python3 tools/audit_report.py`. Le reste du skill (étapes 1 à 4, 6, charte graphique, structure du rapport, principes) est inchangé. La mention d'attribution « Claude Skill and Plugin by Alex Labat » imposée par le skill est conservée dans les rapports.
