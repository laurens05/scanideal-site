#!/usr/bin/env node
/* Tests de la fonction netlify/functions/delais.js avec un faux Airtable (aucun appel réseau).
   Usage : node tools/test-delais.js */
const assert = require('assert');
const { handle, handler, _internals: I } = require('../netlify/functions/delais.js');
const { PDFDocument } = require('../netlify/functions-lib/pdf-lib.min.js');
const ENV = { AIRTABLE_TOKEN: 'patTEST.secret', AIRTABLE_BASE_ID: 'appABC123', AIRTABLE_TABLE_DELAIS: 'tblDELAIS1' };
const NOW = new Date(Date.UTC(2027, 0, 27, 10, 0, 0));
const rec = (maker, code, fr, en, date) => ({ id: 'rec' + code, fields: { Fabricant: maker, 'Série': code, 'Désignation FR': fr, 'Designation EN': en, 'Expédition': date } });
const RECORDS = [
  rec('AK', 'AK 610-650', 'Tables basses en verre', 'Glass coffee tables', '2027-01-11'),          // semaine passée : exclue
  rec('AK', 'AK 1020', 'Boîtes pivotantes', 'Turning boxes', '2027-01-25'),                         // semaine en cours : incluse
  rec('GM', 'GM 4100', 'Chaises Tiger', 'Tiger chairs', '2027-02-05'), rec('GM', 'GM 4100', 'Chaises Tiger', 'Tiger chairs', '2027-02-28'), rec('GM', 'GM 4100', 'Chaises Tiger', 'Tiger chairs', '2027-03-20'),
  rec('XX', 'XX 1', 'Inconnu', 'Unknown', '2027-02-05'), rec('GM', 'GM 1', 'Date absente', 'No date', ''), rec('GM', '', 'Sans série', 'No code', '2027-02-05')
];
const resp = (status, json) => ({ ok: status >= 200 && status < 300, status, json: async () => json });
function fake(opts = {}) {
  const calls = []; const f = async (url, o = {}) => { calls.push({ url, o });
    if ((o.method || 'GET') === 'POST') return opts.lead || resp(200, {});
    if (opts.read) return opts.read; if (opts.pages) return opts.pages.shift(); return resp(200, { records: RECORDS }); };
  f.calls = calls; return f;
}
const ev = (o = {}, body = { email: 'jean@example.com', lang: 'fr' }) => ({ httpMethod: 'POST', headers: { origin: 'https://scanideal.com' }, body: JSON.stringify(body), ...o });
const run = (e, f, env = ENV, extra = {}) => { I.resetCache(); return handle(e, { fetch: f, env, now: NOW, ...extra }); };
let n = 0; const t = async (name, fn) => { try { await fn(); n++; console.log('  ok  ', name); } catch (e) { console.log('  ECHEC', name, '\n       ', e.message); process.exitCode = 1; } };
(async () => {
  await t('le handler exporté n\'a que 2 paramètres (Node 24)', async () => assert.equal(handler.length, 2));
  await t('semaines ISO : 25/01/2027 = S4, 28/12/2026 = S53, 04/01/2027 = S1', async () => {
    assert.deepEqual(I.isoWeek(I.parseDate('2027-01-25')), { week: 4, year: 2027 }); assert.deepEqual(I.isoWeek(I.parseDate('2026-12-28')), { week: 53, year: 2026 }); assert.deepEqual(I.isoWeek(I.parseDate('2027-01-04')), { week: 1, year: 2027 });
  });
  await t('fenêtres : expédition S4, livraison estimée S5-S6 (+1 à +2 semaines)', async () => {
    const w = I.windows(I.parseDate('2027-01-25'), { wk: 'S', months: ['janv.', 'févr.'] }); assert.equal(w.ship, 'S4 (25-31 janv. 2027)'); assert.equal(w.deliv, 'S5 - S6 (1-14 févr. 2027)');
  });
  await t('une date en milieu de semaine est ramenée au lundi (jeudi 28/01 : S4)', async () => assert.equal(I.windows(I.parseDate('2027-01-28'), { wk: 'S', months: ['janv.', 'févr.'] }).ship, 'S4 (25-31 janv. 2027)'));
  await t('passage d\'année : expédition S53/2026, livraison S1-S2 2027', async () => {
    const w = I.windows(I.parseDate('2026-12-28'), { wk: 'S', months: ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'] }); assert.ok(w.ship.startsWith('S53 (28 déc. - 3 janv.')); assert.ok(w.deliv.startsWith('S1 - S2 ('));
  });
  await t('filtrage : semaines passées, fabricants inconnus, dates absentes et séries vides exclus', async () => {
    const rows = I.buildRows(RECORDS, NOW, 'fr'); assert.ok(!rows.some(r => r.code === 'AK 610-650' || r.maker === 'XX' || r.code === 'GM 1' || r.code === '')); assert.ok(rows.some(r => r.code === 'AK 1020'));
  });
  await t('au plus 2 prochaines expéditions par série', async () => { const rows = I.buildRows(RECORDS, NOW, 'fr').filter(r => r.code === 'GM 4100'); assert.equal(rows.length, 2); assert.deepEqual(rows.map(r => +r.date), [+I.parseDate('2027-02-05'), +I.parseDate('2027-02-28')]); });
  await t('désignation en anglais si lang=en', async () => assert.equal(I.buildRows(RECORDS, NOW, 'en').find(r => r.code === 'AK 1020').label, 'Turning boxes'));
  await t('GET refusé (405)', async () => assert.equal((await run(ev({ httpMethod: 'GET' }), fake())).statusCode, 405));
  await t('origine étrangère refusée (403)', async () => assert.equal((await run(ev({ headers: { origin: 'https://evil.example' } }), fake())).statusCode, 403));
  await t('JSON invalide (400) et corps trop gros (413)', async () => { assert.equal((await run(ev({ body: '{x' }), fake())).statusCode, 400); assert.equal((await run(ev({ body: 'x'.repeat(2500) }), fake())).statusCode, 413); });
  for (const bad of ['', 'a', 'a@b', "a'b@x.com", 'a b@x.com']) await t(`e-mail invalide refusé : ${JSON.stringify(bad)}`, async () => { const f = fake(); assert.equal((await run(ev({}, { email: bad }), f)).statusCode, 400); assert.equal(f.calls.length, 0); });
  await t('champ piège rempli : 200 sans appel à Airtable ni PDF', async () => { const f = fake(); const r = await run(ev({}, { email: 'a@b.fr', website: 'x' }), f); assert.equal(r.statusCode, 200); assert.ok(!r.isBase64Encoded); assert.equal(f.calls.length, 0); });
  await t('configuration absente (500)', async () => assert.equal((await run(ev(), fake(), {})).statusCode, 500));
  await t('table des délais absente (500)', async () => assert.equal((await run(ev(), fake(), { ...ENV, AIRTABLE_TABLE_DELAIS: '' })).statusCode, 500));
  await t('succès : PDF valide renvoyé en binaire base64', async () => {
    const r = await run(ev(), fake()); assert.equal(r.statusCode, 200); assert.equal(r.isBase64Encoded, true); assert.equal(r.headers['Content-Type'], 'application/pdf'); assert.ok(/attachment/.test(r.headers['Content-Disposition']));
    const buf = Buffer.from(r.body, 'base64'); assert.equal(buf.slice(0, 5).toString(), '%PDF-'); const doc = await PDFDocument.load(buf); assert.ok(doc.getPageCount() >= 1);
  });
  await t('succès en anglais', async () => assert.equal((await run(ev({}, { email: 'a@b.fr', lang: 'en' }), fake())).statusCode, 200));
  await t('PDF sans aucune expédition à venir : généré quand même', async () => { const r = await run(ev(), fake({ read: resp(200, { records: [] }) })); assert.equal(r.statusCode, 200); assert.equal(Buffer.from(r.body, 'base64').slice(0, 5).toString(), '%PDF-'); });
  await t('beaucoup de lignes : plusieurs pages, caractères spéciaux tolérés', async () => {
    const many = []; for (let i = 0; i < 90; i++) many.push(rec(i % 2 ? 'GM' : 'AK', 'S ' + i, 'Désignation très longue avec œ « guillemets » ’ et ≠ symbole ' + i, 'Long description ' + i, '2027-03-0' + (1 + (i % 9))));
    const r = await run(ev(), fake({ read: resp(200, { records: many }) })); assert.equal(r.statusCode, 200); assert.ok((await PDFDocument.load(Buffer.from(r.body, 'base64'))).getPageCount() >= 2);
  });
  await t('pagination Airtable (offset) suivie', async () => {
    const f = fake({ pages: [resp(200, { records: RECORDS.slice(0, 2), offset: 'itrNEXT' }), resp(200, { records: RECORDS.slice(2) })] }); const r = await run(ev(), f);
    assert.equal(r.statusCode, 200); const gets = f.calls.filter(c => (c.o.method || 'GET') === 'GET'); assert.equal(gets.length, 2); assert.ok(gets[1].url.includes('offset=itrNEXT'));
  });
  await t('lecture Airtable refusée : 502 sans fuite de détails', async () => { const r = await run(ev(), fake({ read: resp(401, {}) })); assert.equal(r.statusCode, 502); assert.ok(!/secret|patTEST|401/.test(r.body)); });
  await t('lecture à la bonne table avec le jeton', async () => { const f = fake(); await run(ev(), f); const c = f.calls[0]; assert.ok(c.url.startsWith('https://api.airtable.com/v0/appABC123/tblDELAIS1?')); assert.equal(c.o.headers.Authorization, 'Bearer patTEST.secret'); });
  await t('sans table des demandes : aucune écriture', async () => { const f = fake(); await run(ev(), f); assert.equal(f.calls.filter(c => c.o.method === 'POST').length, 0); });
  await t('avec table des demandes : la demande est enregistrée', async () => {
    const f = fake(); const r = await run(ev(), f, { ...ENV, AIRTABLE_TABLE_DELAIS_DEMANDES: 'tblLEADS1' }); assert.equal(r.statusCode, 200);
    const p = f.calls.find(c => c.o.method === 'POST'); assert.ok(p.url.endsWith('/tblLEADS1')); const b = JSON.parse(p.o.body); assert.equal(b.typecast, true); const fl = b.records[0].fields;
    assert.equal(fl.Email, 'jean@example.com'); assert.equal(fl.Langue, 'fr'); assert.equal(fl.Statut, 'Nouveau'); assert.ok(fl.Origine.includes('Naver'));
  });
  await t('échec de l\'enregistrement de la demande : le PDF est quand même renvoyé', async () => { const r = await run(ev(), fake({ lead: resp(422, {}) }), { ...ENV, AIRTABLE_TABLE_DELAIS_DEMANDES: 'tblLEADS1' }); assert.equal(r.statusCode, 200); assert.equal(r.isBase64Encoded, true); });
  console.log(`\n${n} tests réussis.`);
})();
