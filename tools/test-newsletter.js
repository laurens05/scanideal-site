#!/usr/bin/env node
/* Tests de la fonction netlify/functions/newsletter.js avec un faux Airtable (aucun appel réseau).
   Usage : node tools/test-newsletter.js */
const assert = require('assert');
const { handler } = require('../netlify/functions/newsletter.js');
const ENV = { AIRTABLE_TOKEN: 'patTEST.secret', AIRTABLE_BASE_ID: 'appABC123', AIRTABLE_TABLE: 'Newsletter' };
const ev = (o = {}) => ({ httpMethod: 'POST', headers: { origin: 'https://scanideal.com' }, body: JSON.stringify({ email: 'jean@example.com' }), ...o });
const resp = (status, json) => ({ ok: status >= 200 && status < 300, status, json: async () => json });
function fake(lookup, create) {
  const calls = [];
  const f = async (url, opts = {}) => { calls.push({ url, opts }); if ((opts.method || 'GET') === 'GET') { if (lookup instanceof Error) throw lookup; return lookup; } return create; };
  f.calls = calls; return f;
}
let n = 0; const t = async (name, fn) => { try { await fn(); n++; console.log('  ok  ', name); } catch (e) { console.log('  ECHEC', name, '\n       ', e.message); process.exitCode = 1; } };
const run = (e, f, env = ENV) => handler(e, {}, { fetch: f, env });
(async () => {
  await t('GET refusé (405)', async () => assert.equal((await run(ev({ httpMethod: 'GET' }), fake())).statusCode, 405));
  await t('origine étrangère refusée (403)', async () => assert.equal((await run(ev({ headers: { origin: 'https://evil.example' } }), fake())).statusCode, 403));
  await t('JSON invalide (400)', async () => assert.equal((await run(ev({ body: '{x' }), fake())).statusCode, 400));
  await t('corps trop gros (413)', async () => assert.equal((await run(ev({ body: 'x'.repeat(2500) }), fake())).statusCode, 413));
  for (const bad of ['', 'a', 'a@b', 'a b@x.com', "a'b@x.com", "x@y.com'); DROP", 'a\\\\b@x.com', 'a@b..c', '@x.com', 'a@@x.com']) {
    await t(`e-mail invalide refusé : ${JSON.stringify(bad)}`, async () => { const f = fake(); assert.equal((await run(ev({ body: JSON.stringify({ email: bad }) }), f)).statusCode, 400); assert.equal(f.calls.length, 0); });
  }
  await t('champ piège rempli : 200 sans appel à Airtable', async () => { const f = fake(); const r = await run(ev({ body: JSON.stringify({ email: 'jean@example.com', website: 'http://spam' }) }), f); assert.equal(r.statusCode, 200); assert.equal(f.calls.length, 0); });
  await t('configuration absente (500)', async () => assert.equal((await run(ev(), fake(), {})).statusCode, 500));
  await t('identifiant de base invalide (500)', async () => assert.equal((await run(ev(), fake(), { ...ENV, AIRTABLE_BASE_ID: 'x/../y' })).statusCode, 500));
  await t('nouvelle inscription : recherche puis création', async () => {
    const f = fake(resp(200, { records: [] }), resp(200, { records: [{ id: 'rec1' }] })); const r = await run(ev(), f);
    assert.equal(r.statusCode, 200); assert.equal(f.calls.length, 2);
    const [g, p] = f.calls; assert.ok(g.url.startsWith('https://api.airtable.com/v0/appABC123/Newsletter?')); assert.equal(g.opts.headers.Authorization, 'Bearer patTEST.secret');
    assert.equal(p.opts.method, 'POST'); assert.deepEqual(JSON.parse(p.opts.body), { records: [{ fields: { Email: 'jean@example.com' } }] });
  });
  await t('déjà inscrit : 200 sans création', async () => { const f = fake(resp(200, { records: [{ id: 'rec1' }] }), resp(200, {})); const r = await run(ev(), f); assert.equal(r.statusCode, 200); assert.equal(JSON.parse(r.body).already, true); assert.equal(f.calls.length, 1); });
  await t('la recherche utilise l\'e-mail en minuscules et reste entre apostrophes', async () => {
    const f = fake(resp(200, { records: [] }), resp(200, {})); await run(ev({ body: JSON.stringify({ email: 'Jean.Dupont@Example.COM' }) }), f);
    const formula = decodeURIComponent(f.calls[0].url.split('filterByFormula=')[1]); assert.equal(formula, "LOWER({Email})='jean.dupont@example.com'");
  });
  await t('recherche en échec : l\'inscription est quand même créée', async () => { const f = fake(new Error('réseau'), resp(200, {})); assert.equal((await run(ev(), f)).statusCode, 200); assert.equal(f.calls.length, 2); });
  await t('Airtable refuse la création : 502 sans fuite de détails', async () => {
    const r = await run(ev(), fake(resp(200, { records: [] }), resp(422, { error: { message: 'UNKNOWN_FIELD_NAME secret-detail' } }))); assert.equal(r.statusCode, 502); assert.ok(!/secret|UNKNOWN|patTEST/.test(r.body));
  });
  await t('colonnes optionnelles ajoutées seulement si leur nom est sûr', async () => {
    const f = fake(resp(200, { records: [] }), resp(200, {}));
    await run(ev(), f, { ...ENV, AIRTABLE_FIELD_EMAIL: 'Adresse e-mail', AIRTABLE_FIELD_SOURCE: 'Source', AIRTABLE_FIELD_DATE: "Date'; X", AIRTABLE_FIELD_CONSENT: 'Consentement' });
    const fields = JSON.parse(f.calls[1].opts.body).records[0].fields;
    assert.deepEqual(Object.keys(fields).sort(), ['Adresse e-mail', 'Consentement', 'Source']); assert.equal(fields.Source, 'scanideal.com'); assert.ok(/consentez/.test(fields.Consentement));
  });
  await t('nom de table encodé dans l\'URL', async () => { const f = fake(resp(200, { records: [] }), resp(200, {})); await run(ev(), f, { ...ENV, AIRTABLE_TABLE: 'Inscrits/2026 ?' }); assert.ok(f.calls[1].url.endsWith('/appABC123/Inscrits%2F2026%20%3F')); });
  console.log(process.exitCode ? '\nDes tests ont échoué.' : `\n${n} tests réussis.`);
})();
