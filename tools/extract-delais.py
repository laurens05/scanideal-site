#!/usr/bin/env python3
"""Extrait les délais d'expédition Naver Collection depuis un PDF fabricant et les écrit en CSV.

Usage :
  python3 tools/extract-delais.py FICHIER.pdf [--maker AK|GM] [--annee 2027] [--ref tools/delais-naver.csv] > sortie.csv
  python3 tools/extract-delais.py --valider      (compare avec le CSV de référence, voir plus bas)

Deux formats de PDF (détectés automatiquement) :
  AK  « Leverings oversigt / Delivery schedule » d'Aksel Kjersgaard : tableau série x semaines.
      Date d'expédition = lundi de la semaine ISO. L'année est déduite du titre « UGE/WEEK n AAAA »
      et du passage de la semaine 52/53 à la semaine 1 (l'année écrite dans les en-têtes de mois est
      parfois fausse : une alerte est émise si elle diffère).
  GM  « Leveringsplan » de Gramrode : calendrier de 3 mois, une date d'expédition par série.

Colonnes du CSV : Fabricant, Série, Désignation FR, Designation EN, Expédition (AAAA-MM-JJ).
Les désignations sont reprises du CSV de référence (par Série). Une série inconnue est marquée
« A TRADUIRE : ... » et signalée sur stderr : à traduire avant d'importer.
Dépendance : pdftotext (poppler-utils). Code de sortie 0 si tout est reconnu, 2 s'il y a des alertes."""
import csv, datetime as dt, html, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, 'delais-naver.csv')
DA_MONTHS = {'januar': 1, 'februar': 2, 'marts': 3, 'april': 4, 'maj': 5, 'juni': 6, 'juli': 7, 'august': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
warnings = []


def warn(msg):
    warnings.append(msg); print('ALERTE : ' + msg, file=sys.stderr)


def words(pdf):
    """Mots d'une page avec leurs coordonnées (pdftotext -bbox)."""
    with tempfile.NamedTemporaryFile(suffix='.html', delete=False) as t:
        out = t.name
    try:
        subprocess.run(['pdftotext', '-bbox', '-f', '1', '-l', '1', pdf, out], check=True)
        raw = open(out, encoding='utf-8').read()
    finally:
        os.unlink(out)
    res = []
    for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', raw):
        x0, y0, x1, y1 = map(float, m.group(1, 2, 3, 4))
        res.append({'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1, 't': html.unescape(m.group(5)), 'xc': (x0 + x1) / 2, 'yc': (y0 + y1) / 2})
    return res


def detect(ws):
    texts = ' '.join(w['t'] for w in ws)
    if 'Leveringsplan' in texts: return 'GM'
    if re.search(r'LEVERINGSOVERSIGT|DELIVERY\s+SCHEDULE', texts, re.I): return 'AK'
    return None


def norm_code(code):
    return re.sub(r'\s*-\s*', '-', re.sub(r'\s+', ' ', code.strip()))


# ---------------------------------------------------------------- AK
def parse_ak(ws, year_hint=None):
    title = ' '.join(w['t'] for w in sorted(ws, key=lambda w: (round(w['y0']), w['x0']))[:20])
    m = re.search(r'WEEK\s+(\d{1,2})\s+(\d{4})', title)
    tw, ty = (int(m.group(1)), int(m.group(2))) if m else (None, year_hint)
    if ty is None: raise SystemExit('Année introuvable : indique --annee')
    hdr = [w for w in ws if w['t'] == 'Uge/Week:']
    if not hdr: raise SystemExit('En-tête « Uge/Week: » introuvable')
    hy = hdr[0]['yc']; x_min = hdr[0]['x1']
    cols = sorted([w for w in ws if abs(w['yc'] - hy) < 4 and w['x0'] > x_min and re.fullmatch(r'\d{1,2}(/\d{1,2})?', w['t'])], key=lambda w: w['xc'])
    if not cols: raise SystemExit('Colonnes de semaines introuvables')
    year, prev, weeks = ty, None, []
    for i, c in enumerate(cols):
        wk = int(c['t'].split('/')[0])
        if '/' in c['t']: warn(f"colonne « {c['t']} » (fin d'année) : semaine {wk} retenue")
        if i == 0 and tw and wk < tw - 20: year += 1
        elif prev is not None and wk < prev: year += 1
        prev = wk
        try: monday = dt.date.fromisocalendar(year, wk, 1)
        except ValueError: raise SystemExit(f'Semaine invalide : {wk}/{year}')
        weeks.append({'xc': c['xc'], 'monday': monday, 'label': c['t']})
    # Vérification : mois écrits au-dessus des semaines
    months = [w for w in ws if abs(w['yc'] - (hy - 22)) < 6 and re.fullmatch(r'[A-Za-z]+', w['t']) and w['t'].lower() in ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')]
    for mo in months:
        yr = [w for w in ws if abs(w['yc'] - mo['yc']) < 3 and w['x0'] > mo['x1'] and w['x0'] - mo['x1'] < 6 and re.fullmatch(r'20\d\d', w['t'])]
        if yr:
            near = min(weeks, key=lambda c: abs(c['xc'] - mo['xc']))
            if int(yr[0]['t']) != near['monday'].year and near['monday'].month >= 1:
                warn(f"en-tête « {mo['t']} {yr[0]['t']} » : l'année attendue d'après les semaines est {near['monday'].year} (coquille du fournisseur probable)")
    labels = [w for w in ws if w['t'] == 'AK' and w['x0'] < x_min - 100]
    rows = []
    for lab in sorted(labels, key=lambda w: w['yc']):
        line = sorted([w for w in ws if abs(w['yc'] - lab['yc']) < 5 and w['x1'] <= x_min + 1], key=lambda w: w['x0'])
        text = ' '.join(w['t'] for w in line)
        mm = re.match(r'AK\s+(\d+(?:\s*-\s*\d+)*)\s+(.*)$', text)
        if not mm: warn(f'ligne non reconnue : {text!r}'); continue
        code = 'AK ' + norm_code(mm.group(1)); desc = mm.group(2)
        en = desc.split('/')[-1].strip(); en = re.sub(r'\s+\d[\d\s\-]*$', '', en).strip() or desc
        cells = [w for w in ws if abs(w['yc'] - lab['yc']) < 6 and w['x0'] > x_min + 5 and re.fullmatch(r'[\d\-]+', w['t'])]
        for c in cells:
            wk = min(weeks, key=lambda k: abs(k['xc'] - c['xc']))
            if abs(wk['xc'] - c['xc']) > 25: warn(f"cellule {c['t']!r} ({code}) hors colonne"); continue
            rows.append(('AK', code, en, wk['monday']))
        if not cells: continue
    return rows


# ---------------------------------------------------------------- GM
def parse_gm(ws, year_hint=None):
    year = year_hint
    if year is None:
        ys = [int(w['t']) for w in ws if re.fullmatch(r'20\d\d', w['t'])]
        if not ys: raise SystemExit('Année introuvable : indique --annee')
        year = ys[0]
    heads = sorted([w for w in ws if w['t'].lower() in DA_MONTHS and w['y0'] < 90], key=lambda w: w['xc'])
    if not heads: raise SystemExit('Mois introuvables')
    # Début de chaque colonne = x des lettres de jours (L, M, T, O, F, S) situées à gauche du titre du mois
    starts = []
    for h in heads:
        cand = [w['x0'] for w in ws if w['y0'] > 88 and re.fullmatch(r'[LMTOFS0]', w['t']) and h['xc'] - 105 <= w['x0'] <= h['xc'] - 70]
        if not cand: raise SystemExit(f"Colonne du mois {h['t']} introuvable")
        starts.append(min(cand))
    bounds = [starts[i + 1] - 2 if i + 1 < len(starts) else 1e9 for i in range(len(starts))]
    col_of = lambda x: next(i for i, b in enumerate(bounds) if x < b)
    body = [w for w in ws if w['y0'] > 88 and w['y0'] < 780]
    rows = []
    for ci, h in enumerate(heads):
        mon = DA_MONTHS[h['t'].lower()]
        colw = [w for w in body if col_of(w['x0']) == ci]
        ints = [w for w in colw if re.fullmatch(r'\d{1,2}', w['t']) and 1 <= int(w['t']) <= 31]
        if not ints: continue
        m0 = min(w['x0'] for w in ints)
        days = sorted([w for w in ints if w['x0'] < m0 + 6], key=lambda w: w['yc'])
        text = {id(d): [] for d in days}
        xtext = max(d['x1'] for d in days) + 1          # le texte d'une case commence après le numéro du jour
        for w in colw:
            if w['x0'] < xtext or w in days: continue
            d = min(days, key=lambda d: abs(d['yc'] - w['yc']))
            if abs(d['yc'] - w['yc']) > 16: continue
            text[id(d)].append(w)
        for d in days:
            ln = {}
            for w in text[id(d)]: ln.setdefault(round(w['yc'] / 3), []).append(w)
            s = ' '.join(' '.join(x['t'] for x in sorted(v, key=lambda x: x['x0'])) for _, v in sorted(ln.items()))
            if not s.startswith('GM'): continue            # jours fériés et lignes vides
            try: date = dt.date(year, mon, int(d['t']))
            except ValueError: warn(f"date invalide {d['t']}/{mon}/{year}"); continue
            for entry in re.split(r'(?<!&) (?=GM \d)', s):
                rows.append(('GM', gm_code(entry.strip()), entry.strip(), date))
    return rows


def gm_code(entry):
    m = re.match(r'^(GM \d+)\s+\w+\s+&\s+(GM \d+)\s+\w+$', entry)
    if m: return f'{m.group(1)} / {m.group(2)}'
    m = re.match(r'^(GM [\d]+(?:\s*[/\-]\s*\d+)*)', entry)
    return norm_gm(m.group(1)) if m else entry


def norm_gm(code):
    code = re.sub(r'\s*/\s*', ' / ', code)       # « 585/586 » -> « 585 / 586 »
    return re.sub(r'\s*-\s*', '-', re.sub(r'\s+', ' ', code)).strip()


# ---------------------------------------------------------------- Traductions
def load_ref(path):
    ref = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, encoding='utf-8')):
            ref.setdefault((r['Fabricant'], r['Série']), (r['Désignation FR'], r['Designation EN']))
    return ref


def to_csv(rows, ref, out):
    w = csv.writer(out, lineterminator='\n'); w.writerow(['Fabricant', 'Série', 'Désignation FR', 'Designation EN', 'Expédition'])
    unknown = set()
    for maker, code, label, date in sorted(rows, key=lambda r: (r[0], r[3], r[1])):
        fr_en = ref.get((maker, code))
        if not fr_en:
            unknown.add((maker, code, label)); fr_en = (f'A TRADUIRE : {label}', f'A TRADUIRE : {label}')
        w.writerow([maker, code, fr_en[0], fr_en[1], date.isoformat()])
    for maker, code, label in sorted(unknown): warn(f'série inconnue {code!r} ({label!r}) : à traduire (FR et EN) avant import')


def extract(pdf, maker=None, year=None):
    ws = words(pdf); maker = maker or detect(ws)
    if maker == 'AK': return 'AK', parse_ak(ws, year)
    if maker == 'GM': return 'GM', parse_gm(ws, year)
    raise SystemExit('Format de PDF non reconnu (ni Aksel Kjersgaard, ni Gramrode)')


def valider():
    """Compare l'extraction avec le CSV de référence pour les deux PDF d'origine (fournis en argument)."""
    ref_rows = list(csv.DictReader(open(REF, encoding='utf-8')))
    ok = True
    for pdf in sys.argv[2:]:
        maker, rows = extract(pdf)
        got = {(m, c, d.isoformat()) for m, c, _, d in rows}
        want = {(r['Fabricant'], r['Série'], r['Expédition']) for r in ref_rows if r['Fabricant'] == maker}
        print(f'{pdf}: {maker} extrait={len(got)} référence={len(want)} manquants={sorted(want - got)} en trop={sorted(got - want)}')
        ok &= got == want
    sys.exit(0 if ok and not warnings else 2)


if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == '--valider': valider()
    opt = lambda n: args[args.index(n) + 1] if n in args else None
    pdf = next((a for i, a in enumerate(args) if not a.startswith('--') and (i == 0 or not args[i - 1].startswith('--'))), None)
    if not pdf: raise SystemExit(__doc__)
    maker, rows = extract(pdf, opt('--maker'), int(opt('--annee')) if opt('--annee') else None)
    if not rows: warn('aucune ligne extraite')
    to_csv(rows, load_ref(opt('--ref') or REF), sys.stdout)
    sys.exit(2 if warnings else 0)
