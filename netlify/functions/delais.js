/* Délais Naver Collection : génère un PDF des délais de livraison approximatifs à partir d'une table Airtable.
   Appelée par le bouton « Délais Naver Collection » de la page marque : POST /.netlify/functions/delais
   Corps JSON : {"email","lang":"fr"|"en","website":""}  (« website » = champ piège anti-robots)
   Réponse : le fichier PDF (application/pdf).

   Variables d'environnement à définir dans Netlify, jamais dans le code :
     AIRTABLE_TOKEN                  jeton Airtable (le même que pour la newsletter et le contact)
     AIRTABLE_BASE_ID                identifiant de la base (commence par « app »)
     AIRTABLE_TABLE_DELAIS           nom ou identifiant (« tbl… ») de la table des délais
   Optionnelle :
     AIRTABLE_TABLE_DELAIS_DEMANDES  table qui enregistre chaque demande (colonnes Email, Date, Langue, Origine, Statut)

   Colonnes de la table des délais (noms exacts) : Fabricant, Série, Désignation FR, Designation EN, Expédition
   « Expédition » = date d'expédition départ usine (pour une semaine, le lundi de cette semaine).
   Livraison estimée = semaine d'expédition + 1 à + 2 semaines de transport. */
const API = 'https://api.airtable.com/v0';
const ALLOWED_ORIGINS = ['https://scanideal.com', 'https://www.scanideal.com'];
const EMAIL_RE = /^[A-Za-z0-9.!#$%&*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;
const F = { maker: 'Fabricant', code: 'Série', fr: 'Désignation FR', en: 'Designation EN', date: 'Expédition' };
const TRANSPORT_MIN = 1, TRANSPORT_MAX = 2;   // semaines de transport ajoutées à la semaine d'expédition
const MAX_PER_SERIES = 2;                     // nombre de prochaines expéditions affichées par série
const CACHE_MS = 5 * 60 * 1000;
let cache = { at: 0, rows: null };

const reply = (status, body) => ({ statusCode: status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });

const T = {
  fr: {
    title: 'Délais Naver Collection', sub: 'Délais de livraison approximatifs', gen: 'Document généré le',
    makers: { GM: 'Gramrode (GM)', AK: 'Aksel Kjersgaard (AK)' },
    cols: ['Série', 'Désignation', 'Expédition usine', 'Livraison estimée'], wk: 'S', empty: 'Aucune expédition planifiée pour le moment. Contactez-nous pour connaître les délais.',
    notes: ['Délais indicatifs, départ usine (EXW) au Danemark, fournis par les fabricants Gramrode et Aksel Kjersgaard. Ils peuvent évoluer.',
      'Livraison estimée = semaine d\'expédition + ' + TRANSPORT_MIN + ' à ' + TRANSPORT_MAX + ' semaines de transport vers la France.',
      'Pour un délai ferme sur votre projet : info@scanideal.com'],
    months: ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'], page: 'Page'
  },
  en: {
    title: 'Naver Collection lead times', sub: 'Approximate delivery times', gen: 'Document generated on',
    makers: { GM: 'Gramrode (GM)', AK: 'Aksel Kjersgaard (AK)' },
    cols: ['Series', 'Description', 'Factory dispatch', 'Estimated delivery'], wk: 'W', empty: 'No dispatch scheduled at the moment. Please contact us for lead times.',
    notes: ['Indicative lead times, ex works (EXW) Denmark, provided by the manufacturers Gramrode and Aksel Kjersgaard. They may change.',
      'Estimated delivery = dispatch week + ' + TRANSPORT_MIN + ' to ' + TRANSPORT_MAX + ' weeks of transport to France.',
      'For a firm lead time on your project: info@scanideal.com'],
    months: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], page: 'Page'
  }
};

// ---- Dates (tout en UTC) ----
const DAY = 86400000;
const parseDate = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); if (!m) return null; const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])); return isNaN(d) ? null : d; };
const mondayOf = d => { const x = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate())); const wd = (x.getUTCDay() + 6) % 7; return new Date(x.getTime() - wd * DAY); };
const isoWeek = d => { const m = mondayOf(d); const th = new Date(m.getTime() + 3 * DAY); const y = th.getUTCFullYear(); const jan4 = new Date(Date.UTC(y, 0, 4)); return { week: 1 + Math.round((mondayOf(th).getTime() - mondayOf(jan4).getTime()) / (7 * DAY)), year: y }; };
const fmtDay = (d, L) => d.getUTCDate() + ' ' + L.months[d.getUTCMonth()];
const fmtRange = (a, b, L) => a.getUTCMonth() === b.getUTCMonth() ? a.getUTCDate() + '-' + b.getUTCDate() + ' ' + L.months[b.getUTCMonth()] : fmtDay(a, L) + ' - ' + fmtDay(b, L);

/** Calcule, pour une ligne (date d'expédition), les semaines et dates d'expédition et de livraison estimée. */
function windows(date, L) {
  const m = mondayOf(date), sun = new Date(m.getTime() + 6 * DAY);
  const d1 = new Date(m.getTime() + TRANSPORT_MIN * 7 * DAY), d2 = new Date(m.getTime() + TRANSPORT_MAX * 7 * DAY + 6 * DAY);
  const w0 = isoWeek(m), w1 = isoWeek(d1), w2 = isoWeek(d2);
  const ship = L.wk + w0.week + ' (' + fmtRange(m, sun, L) + ' ' + w0.year + ')';
  const wk = w1.week === w2.week ? L.wk + w1.week : L.wk + w1.week + ' - ' + L.wk + w2.week;
  const deliv = wk + ' (' + fmtRange(d1, d2, L) + ' ' + w2.year + ')';
  return { ship, deliv };
}

/** Regroupe et filtre les lignes Airtable : expéditions à venir (semaine en cours incluse), triées par fabricant, série puis date. */
function buildRows(records, now, lang) {
  const L = T[lang], start = mondayOf(now), out = [];
  for (const r of records) {
    const f = r.fields || {}, date = parseDate(f[F.date]), maker = String(f[F.maker] || '').trim().toUpperCase(), code = String(f[F.code] || '').trim();
    if (!date || !code || !(maker in L.makers) || date < start) continue;
    out.push({ maker, code, label: String((lang === 'en' ? f[F.en] || f[F.fr] : f[F.fr] || f[F.en]) || '').trim(), date });
  }
  out.sort((a, b) => a.maker.localeCompare(b.maker) || a.date - b.date || a.code.localeCompare(b.code, 'fr', { numeric: true }));
  const per = {}, kept = [];
  for (const r of out) { const k = r.maker + '|' + r.code; per[k] = (per[k] || 0) + 1; if (per[k] <= MAX_PER_SERIES) kept.push(r); }
  // Série par série : on regroupe les lignes d'une même série ensemble, dans l'ordre de leur première expédition
  const first = {}; for (const r of kept) { const k = r.maker + '|' + r.code; if (!(k in first)) first[k] = r.date; }
  kept.sort((a, b) => a.maker.localeCompare(b.maker) || first[a.maker + '|' + a.code] - first[b.maker + '|' + b.code] || (a.maker + a.code).localeCompare(b.maker + b.code) || a.date - b.date);
  return kept.map(r => ({ ...r, ...windows(r.date, L) }));
}

// ---- PDF ----
const clean = s => String(s == null ? '' : s).replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/ | /g, ' ').replace(/[^\x20-\x7e¡-ÿ–—€]/g, '');

async function makePdf(rows, lang, now, deps) {
  const { PDFDocument, StandardFonts, rgb } = deps.pdfLib || require('../functions-lib/pdf-lib.min.js');
  const L = T[lang], pdf = await PDFDocument.create();
  pdf.setTitle(clean(L.title)); pdf.setAuthor('Scanideal'); pdf.setCreator('scanideal.com');
  const font = await pdf.embedFont(StandardFonts.Helvetica), bold = await pdf.embedFont(StandardFonts.HelveticaBold);
  const W = 595.28, H = 841.89, M = 44, ink = rgb(0.11, 0.106, 0.098), grey = rgb(0.42, 0.40, 0.36), line = rgb(0.80, 0.77, 0.72), band = rgb(0.957, 0.941, 0.914);
  const colX = [M, M + 74, M + 216, M + 336], colW = [70, 138, 116, W - 2 * M - 336];
  const wrap = (txt, f, size, maxW) => { const words = clean(txt).split(/\s+/).filter(Boolean), lines = []; let cur = ''; for (const w of words) { const t = cur ? cur + ' ' + w : w; if (f.widthOfTextAtSize(t, size) <= maxW) cur = t; else { if (cur) lines.push(cur); cur = w; } } if (cur) lines.push(cur); return lines.length ? lines : ['']; };
  let page, y, n = 0;
  const footer = p => { p.drawText(clean('Scanideal  -  scanideal.com  -  ' + L.page + ' ' + p.__n), { x: M, y: 24, size: 8, font, color: grey }); };
  const newPage = first => {
    page = pdf.addPage([W, H]); page.__n = ++n; y = H - M;
    if (first) {
      page.drawText('SCANIDEAL', { x: M, y: y - 12, size: 11, font: bold, color: ink });
      y -= 40; page.drawText(clean(L.title), { x: M, y, size: 20, font: bold, color: ink });
      y -= 20; page.drawText(clean(L.sub), { x: M, y, size: 11, font, color: grey });
      const d = L.gen + ' ' + now.getUTCDate() + ' ' + L.months[now.getUTCMonth()] + ' ' + now.getUTCFullYear();
      y -= 15; page.drawText(clean(d), { x: M, y, size: 9, font, color: grey }); y -= 22;
    } else y -= 6;
    footer(page);
  };
  const header = () => { page.drawRectangle({ x: M - 4, y: y - 6, width: W - 2 * M + 8, height: 20, color: band }); L.cols.forEach((c, i) => page.drawText(clean(c), { x: colX[i], y: y, size: 8.5, font: bold, color: ink })); y -= 16; };
  newPage(true);
  if (!rows.length) { for (const ln of wrap(L.empty, font, 11, W - 2 * M)) { page.drawText(ln, { x: M, y, size: 11, font, color: ink }); y -= 16; } }
  let maker = null, lastKey = null;
  for (const r of rows) {
    if (r.maker !== maker) {
      if (y < 150) newPage(false);
      y -= maker ? 28 : 0; page.drawText(clean(L.makers[r.maker]), { x: M, y, size: 12.5, font: bold, color: ink }); y -= 18; header(); maker = r.maker; lastKey = null;
    }
    const k = r.maker + '|' + r.code, same = k === lastKey;
    const cells = [same ? '' : r.code, same ? '' : r.label, r.ship, r.deliv], wrapped = cells.map((c, i) => wrap(c, i === 0 ? bold : font, 9, colW[i] - 4)), h = Math.max(...wrapped.map(w => w.length)) * 12 + 6;
    if (y - h < 70) { newPage(false); header(); }
    wrapped.forEach((ls, i) => ls.forEach((t, j) => t && page.drawText(t, { x: colX[i], y: y - 9 - j * 12, size: 9, font: i === 0 ? bold : font, color: ink })));
    y -= h; page.drawLine({ start: { x: M, y }, end: { x: W - M, y }, thickness: 0.4, color: line }); lastKey = k;
  }
  y -= 18; if (y < 110) newPage(false);
  for (const note of L.notes) for (const ln of wrap(note, font, 8.5, W - 2 * M)) { page.drawText(ln, { x: M, y, size: 8.5, font, color: grey }); y -= 12; }
  return Buffer.from(await pdf.save()).toString('base64');
}

async function call(url, opts, timeoutMs = 8000) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), timeoutMs);
  try { return await fetch(url, { ...opts, signal: ctl.signal }); } finally { clearTimeout(t); }
}

async function loadRecords(url, headers, doFetch, now) {
  if (cache.rows && now - cache.at < CACHE_MS) return cache.rows;
  const all = []; let offset = '';
  for (let i = 0; i < 10; i++) {
    const q = '?pageSize=100' + Object.values(F).map(f => '&fields%5B%5D=' + encodeURIComponent(f)).join('') + (offset ? '&offset=' + encodeURIComponent(offset) : '');
    const r = await doFetch(url + q, { headers });
    if (!r.ok) { const e = new Error('airtable ' + r.status); e.status = r.status; throw e; }
    const j = await r.json(); all.push(...(j.records || [])); offset = j.offset; if (!offset) break;
  }
  cache = { at: now, rows: all }; return all;
}

const handle = async (event, deps) => {
  deps = deps || {};                                                          // injection pour les tests uniquement
  const doFetch = deps.fetch || call;
  const env = deps.env || process.env;
  const now = deps.now || new Date();
  if (event.httpMethod !== 'POST') return reply(405, { ok: false, error: 'method' });
  const origin = event.headers && (event.headers.origin || event.headers.Origin);
  if (origin && !ALLOWED_ORIGINS.includes(origin) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin)) return reply(403, { ok: false, error: 'origin' });
  if ((event.body || '').length > 2000) return reply(413, { ok: false, error: 'size' });
  let data;
  try { data = JSON.parse(event.body || '{}'); } catch (e) { return reply(400, { ok: false, error: 'json' }); }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return reply(400, { ok: false, error: 'json' });
  if (data.website) return reply(200, { ok: true });                       // champ piège rempli : robot, on répond « ok » sans rien produire
  const email = typeof data.email === 'string' ? data.email.trim() : '';
  if (email.length > 254 || !EMAIL_RE.test(email)) return reply(400, { ok: false, error: 'email' });
  const lang = data.lang === 'en' ? 'en' : 'fr';

  const token = env.AIRTABLE_TOKEN, base = env.AIRTABLE_BASE_ID, table = env.AIRTABLE_TABLE_DELAIS;
  if (!token || !/^app[A-Za-z0-9]+$/.test(base || '') || !table) { console.error('delais: configuration Airtable absente ou invalide'); return reply(500, { ok: false, error: 'config' }); }
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

  let pdfBase64;
  try {
    const records = await loadRecords(`${API}/${encodeURIComponent(base)}/${encodeURIComponent(table)}`, headers, doFetch, now.getTime());
    pdfBase64 = await makePdf(buildRows(records, now, lang), lang, now, deps);
  } catch (e) {
    console.error('delais: lecture Airtable ou génération PDF impossible', e && (e.status || e.name));
    return reply(502, { ok: false, error: 'upstream' });
  }

  // Enregistrement de la demande (facultatif, sans bloquer le téléchargement)
  const leads = env.AIRTABLE_TABLE_DELAIS_DEMANDES;
  if (leads) {
    try {
      const fields = { Email: email, Date: now.toISOString(), Langue: lang, Origine: 'Délais Naver Collection (scanideal.com)', Statut: 'Nouveau' };
      const r = await doFetch(`${API}/${encodeURIComponent(base)}/${encodeURIComponent(leads)}`, { method: 'POST', headers, body: JSON.stringify({ records: [{ fields }], typecast: true }) });
      if (!r.ok) console.error('delais: enregistrement de la demande refusé', r.status);
    } catch (e) { console.error('delais: enregistrement de la demande impossible', e && e.name); }
  }

  return { statusCode: 200, isBase64Encoded: true, body: pdfBase64, headers: { 'Content-Type': 'application/pdf', 'Content-Disposition': 'attachment; filename="delais-naver-collection.pdf"', 'Cache-Control': 'no-store' } };
};

// Signature à 2 paramètres obligatoire (Node 24 : un 3e paramètre est pris pour un callback et fait planter la fonction)
exports.handler = async (event, context) => handle(event);
exports.handle = handle;
exports._internals = { buildRows, windows, isoWeek, mondayOf, parseDate, resetCache: () => { cache = { at: 0, rows: null }; } };
