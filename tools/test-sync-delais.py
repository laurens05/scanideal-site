#!/usr/bin/env python3
"""Tests de tools/sync-delais.py avec un faux Airtable local (aucun appel réseau). Usage : python3 tools/test-sync-delais.py"""
import csv, http.server, json, os, re, subprocess, sys, tempfile, threading, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__)); SYNC = os.path.join(HERE, 'sync-delais.py')
DB, LOG, FAIL = [], [], {'on': False}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self): n = int(self.headers.get('Content-Length') or 0); return json.loads(self.rfile.read(n) or b'{}')
    def do_GET(self):
        LOG.append('GET'); u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
        if self.headers.get('Authorization') != 'Bearer placeholder': return self.send(401, {})
        m = re.search(r"\{Fabricant\}='(\w+)'", q.get('filterByFormula', [''])[0]); mk = m.group(1) if m else None
        recs = [r for r in DB if not mk or r['fields']['Fabricant'] == mk]
        off = int(q.get('offset', ['0'])[0]); page = recs[off:off + 100]
        self.send(200, {'records': page, **({'offset': str(off + 100)} if off + 100 < len(recs) else {})})
    def do_POST(self):
        LOG.append('POST')
        if FAIL['on']: return self.send(422, {})
        b = self.body(); assert len(b['records']) <= 10 and b.get('typecast') is True
        for r in b['records']: DB.append({'id': 'rec%d' % (len(DB) + 1000 + len(LOG)), 'fields': r['fields']})
        self.send(200, {'records': b['records']})
    def do_DELETE(self):
        LOG.append('DELETE'); ids = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('records[]', []); assert len(ids) <= 10
        DB[:] = [r for r in DB if r['id'] not in ids]; self.send(200, {})


srv = http.server.HTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
ENV = {**os.environ, 'AIRTABLE_API': 'http://127.0.0.1:%d/v0' % srv.server_port}; ENV.pop('AIRTABLE_TOKEN', None)
tmp = tempfile.mkdtemp(); n = 0; fails = 0


def write_csv(name, rows):
    p = os.path.join(tmp, name)
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['Fabricant', 'Série', 'Désignation FR', 'Designation EN', 'Expédition']); w.writerows(rows)
    return p


def sync(path, *extra):
    LOG.clear(); r = subprocess.run([sys.executable, SYNC, path, '--base', 'appTEST', '--table', 'tblTEST', *extra], capture_output=True, text=True, env=ENV)
    return r.returncode, r.stdout + r.stderr


def t(name, fn):
    global n, fails
    try: fn(); n += 1; print('  ok  ', name)
    except AssertionError as e: fails += 1; print('  ECHEC', name, '\n       ', e)


AK = [('AK', 'AK %d' % (1000 + i), 'Désignation %d' % i, 'Description %d' % i, '2027-02-%02d' % (1 + i % 28)) for i in range(25)]
GM = [('GM', 'GM 3200', 'Tables Plank', 'Plank tables', '2027-02-04')]
DB.append({'id': 'recGM1', 'fields': dict(zip(['Fabricant', 'Série', 'Désignation FR', 'Designation EN', 'Expédition'], GM[0]))})


def test_simulation():
    c, out = sync(write_csv('ak.csv', AK)); assert c == 0 and 'Simulation' in out and '"a_creer": 25' in out, out; assert 'POST' not in LOG and 'DELETE' not in LOG
def test_apply_empty():
    c, out = sync(write_csv('ak.csv', AK), '--appliquer'); assert c == 0 and '25 créées, 0 supprimées' in out, out; assert LOG.count('POST') == 3, LOG
    assert sum(1 for r in DB if r['fields']['Fabricant'] == 'AK') == 25
def test_idempotent():
    c, out = sync(write_csv('ak.csv', AK), '--appliquer'); assert c == 0 and '0 créées, 0 supprimées' in out, out; assert 'POST' not in LOG and 'DELETE' not in LOG
def test_one_moved():
    rows = [list(r) for r in AK]; rows[3][4] = '2027-03-15'
    c, out = sync(write_csv('ak2.csv', rows), '--appliquer'); assert c == 0 and '1 créées, 1 supprimées' in out, out
    assert any(r['fields']['Série'] == 'AK 1003' and r['fields']['Expédition'] == '2027-03-15' for r in DB)
def test_other_maker_untouched():
    assert any(r['id'] == 'recGM1' for r in DB) and sum(1 for r in DB if r['fields']['Fabricant'] == 'GM') == 1
def test_guard_mass_delete():
    before = len(DB); c, out = sync(write_csv('few.csv', AK[:2]), '--appliquer'); assert c == 3 and 'REFUS' in out and '60' in out, out; assert len(DB) == before and 'POST' not in LOG
def test_force():
    c, out = sync(write_csv('few.csv', AK[:2]), '--appliquer', '--forcer'); assert c == 0 and sum(1 for r in DB if r['fields']['Fabricant'] == 'AK') == 2, out
def test_a_traduire():
    c, out = sync(write_csv('x.csv', [('AK', 'AK 9', 'A TRADUIRE : x', 'A TRADUIRE : x', '2027-02-01')]), '--appliquer'); assert c == 3 and 'TRADUIRE' in out and 'POST' not in LOG
def test_mixed():
    c, out = sync(write_csv('m.csv', AK[:1] + GM), '--appliquer'); assert c == 3 and 'un seul fabricant' in out and 'POST' not in LOG
def test_airtable_error():
    FAIL['on'] = True
    try: c, out = sync(write_csv('ak3.csv', [list(r) for r in AK[:2]] + [['AK', 'AK 7777', 'Nouveau', 'New', '2027-02-01']]), '--appliquer'); assert c != 0 and '422' in out, out
    finally: FAIL['on'] = False

def test_exporter():
    p = os.path.join(tmp, 'ref.csv'); r = subprocess.run([sys.executable, SYNC, '--exporter', p, '--base', 'appTEST', '--table', 'tblTEST'], capture_output=True, text=True, env=ENV)
    assert r.returncode == 0 and 'lignes exportées' in r.stdout, r.stdout + r.stderr
    rows = list(csv.DictReader(open(p, encoding='utf-8'))); assert len(rows) == len(DB) and set(rows[0]) == {'Fabricant', 'Série', 'Désignation FR', 'Designation EN', 'Expédition'}

for name, fn in [('simulation : rien n\'est écrit', test_simulation), ('table vide : 25 lignes créées par lots de 10', test_apply_empty), ('2e passage identique : aucune écriture', test_idempotent),
                 ('une date déplacée : 1 suppression + 1 création', test_one_moved), ('les lignes de l\'autre fabricant restent intactes', test_other_maker_untouched),
                 ('garde-fou : suppression massive refusée', test_guard_mass_delete), ('--forcer lève le garde-fou', test_force), ('« A TRADUIRE » refusé', test_a_traduire),
                 ('CSV mélangeant deux fabricants refusé', test_mixed), ('erreur Airtable : arrêt avec le code HTTP', test_airtable_error), ('export de la table en CSV', test_exporter)]: t(name, fn)
print('\n%d tests réussis.' % n); sys.exit(1 if fails else 0)
