#!/usr/bin/env python3
"""Met à jour la table Airtable « Délais » à partir d'un CSV produit par tools/extract-delais.py.

Usage :
  python3 tools/sync-delais.py FICHIER.csv --base appXXXX --table tblYYYY            (simulation, n'écrit rien)
  python3 tools/sync-delais.py FICHIER.csv --base appXXXX --table tblYYYY --appliquer (écrit dans Airtable)
  python3 tools/sync-delais.py --exporter reference.csv --base appXXXX --table tblYYYY (exporte la table en CSV :
      à passer à extract-delais.py --ref reference.csv pour réutiliser les désignations déjà en place)

Le CSV contient les lignes d'UN fabricant (colonne Fabricant). Le script compare avec les lignes existantes
de ce fabricant (clé : Série + Expédition) puis supprime les lignes disparues et crée les nouvelles :
les lignes inchangées ne sont pas touchées (la table n'est jamais vide pendant la mise à jour).

Garde-fous (refus, code de sortie 3, sauf --forcer) :
  - une désignation « A TRADUIRE » dans le CSV ;
  - plus de 60 % des lignes existantes supprimées d'un coup ;
  - CSV vide ou mélangeant plusieurs fabricants.

Jeton : variable AIRTABLE_TOKEN si elle existe ; sinon un jeton factice est envoyé et le proxy de la session
cloud le remplace par le vrai (identifiant enregistré sur l'environnement), voir la tâche planifiée."""
import csv, json, os, sys, urllib.parse, urllib.request, urllib.error

API = os.environ.get('AIRTABLE_API', 'https://api.airtable.com/v0')
FIELDS = ['Fabricant', 'Série', 'Désignation FR', 'Designation EN', 'Expédition']


def call(method, url, body=None):
    token = os.environ.get('AIRTABLE_TOKEN', 'placeholder')
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise SystemExit(f'Airtable a répondu {e.code} pour {method} {url.split("?")[0].rsplit("/", 1)[-1]}')


def existing(base, table, maker):
    out, offset = [], ''
    while True:
        q = {'pageSize': '100', 'filterByFormula': "{Fabricant}='%s'" % maker}
        if offset: q['offset'] = offset
        url = f'{API}/{base}/{urllib.parse.quote(table)}?' + urllib.parse.urlencode(q) + ''.join('&fields%5B%5D=' + urllib.parse.quote(f) for f in FIELDS)
        j = call('GET', url); out += j.get('records', []); offset = j.get('offset', '')
        if not offset: return out


def exporter(path, base, table):
    """Exporte toute la table en CSV (sert de référence de traductions à extract-delais.py --ref)."""
    out, offset = [], ''
    while True:
        q = {'pageSize': '100'}
        if offset: q['offset'] = offset
        url = f'{API}/{base}/{urllib.parse.quote(table)}?' + urllib.parse.urlencode(q) + ''.join('&fields%5B%5D=' + urllib.parse.quote(f) for f in FIELDS)
        j = call('GET', url); out += j.get('records', []); offset = j.get('offset', '')
        if not offset: break
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(FIELDS)
        for rec in out:
            fl = rec.get('fields', {}); w.writerow([fl.get(k, '') for k in FIELDS])
    print(f'{len(out)} lignes exportées vers {path}'); return 0


def main(argv):
    if '--exporter' in argv:
        path = argv[argv.index('--exporter') + 1]; opt = lambda n: argv[argv.index(n) + 1] if n in argv else None
        if not opt('--base') or not opt('--table'): raise SystemExit('--base et --table sont obligatoires')
        return exporter(path, opt('--base'), opt('--table'))
    if not argv or argv[0].startswith('--'): raise SystemExit(__doc__)
    path = argv[0]; opt = lambda n: argv[argv.index(n) + 1] if n in argv else None
    base, table = opt('--base'), opt('--table'); apply, force = '--appliquer' in argv, '--forcer' in argv
    if not base or not table: raise SystemExit('--base et --table sont obligatoires')
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    makers = {r['Fabricant'] for r in rows}
    if len(makers) != 1: print('REFUS : le CSV doit contenir un seul fabricant (trouvé : %s)' % sorted(makers)); return 3
    maker = makers.pop()
    if any('A TRADUIRE' in r['Désignation FR'] or 'A TRADUIRE' in r['Designation EN'] for r in rows) and not force:
        print('REFUS : désignations « A TRADUIRE » à compléter avant import'); return 3
    new = {(r['Série'], r['Expédition']): r for r in rows}
    old = {}
    for rec in existing(base, table, maker):
        f = rec.get('fields', {}); old[(f.get('Série', ''), f.get('Expédition', ''))] = rec['id']
    to_del = [rid for k, rid in old.items() if k not in new]
    to_add = [new[k] for k in new if k not in old]
    print(json.dumps({'fabricant': maker, 'csv': len(new), 'existantes': len(old), 'a_supprimer': len(to_del), 'a_creer': len(to_add), 'inchangees': len(new) - len(to_add)}, ensure_ascii=False))
    if old and len(to_del) > 0.6 * len(old) and not force:
        print('REFUS : plus de 60 %% des lignes existantes seraient supprimées (%d sur %d). Vérifier le PDF, puis --forcer si c\'est voulu.' % (len(to_del), len(old))); return 3
    if not apply: print('Simulation : rien n\'a été écrit. Ajouter --appliquer pour écrire.'); return 0
    for i in range(0, len(to_add), 10):
        call('POST', f'{API}/{base}/{urllib.parse.quote(table)}', {'records': [{'fields': {k: r[k] for k in FIELDS}} for r in to_add[i:i + 10]], 'typecast': True})
    for i in range(0, len(to_del), 10):
        call('DELETE', f'{API}/{base}/{urllib.parse.quote(table)}?' + '&'.join('records%5B%5D=' + x for x in to_del[i:i + 10]))
    print('Mise à jour effectuée : %d créées, %d supprimées.' % (len(to_add), len(to_del))); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
