#!/usr/bin/env node
/* Tests de la fonction netlify/functions/contact.js avec un faux Airtable (aucun appel réseau).
   Usage : node tools/test-contact.js */
const assert = require('assert');
const { handle, handler } = require('../netlify/functions/contact.js');
const ENV = { AIRTABLE_TOKEN: 'patTEST.secret', AIRTABLE_BASE_ID: 'appABC123', AIRTABLE_TABLE_CONTACT: 'tblCONTACT1' };
const OK = { name: 'Jean Dupont', email: 'jean@example.com', company: 'Atelier Dupont', profile: 'Architecte', message: 'Bonjour, je souhaite un chiffrage.' };
const ev = (o = {}, body = OK) => ({ httpMethod: 'POST', headers: { origin: 'https://scanideal.com' }, body: JSON.stringify(body), ...o });
const resp = status => ({ ok: status >= 200 && status < 300, status, json: async () => ({}) });
const fake = r => { const calls = []; const f = async (url, opts = {}) => { calls.push({ url, opts }); if (r instanceof Error) throw r; return r; }; f.calls = calls; return f; };
const run = (e, f, env = ENV) => handle(e, { fetch: f, env });
let n = 0; const t = async (name, fn) => { try { await fn(); n++; console.log('  ok  ', name); } catch (e) { console.log('  ECHEC', name, '\n       ', e.message); process.exitCode = 1; } };
(async () => {
  await t('le handler exporté n\'a que 2 paramètres (Node 24)', async () => assert.equal(handler.length, 2));
  await t('GET refusé (405)', async () => assert.equal((await run(ev({ httpMethod: 'GET' }), fake(resp(200)))).statusCode, 405));
  await t('origine étrangère refusée (403)', async () => assert.equal((await run(ev({ headers: { origin: 'https://evil.example' } }), fake(resp(200)))).statusCode, 403));
  await t('JSON invalide (400)', async () => assert.equal((await run(ev({ body: '{x' }), fake(resp(200)))).statusCode, 400));
  await t('corps JSON non objet (400)', async () => assert.equal((await run(ev({ body: '[1]' }), fake(resp(200)))).statusCode, 400));
  await t('corps trop gros (413)', async () => assert.equal((await run(ev({ body: 'x'.repeat(13000) }), fake(resp(200)))).statusCode, 413));
  for (const [label, body] of [['nom manquant', { ...OK, name: '' }], ['message manquant', { ...OK, message: '  ' }], ['e-mail manquant', { ...OK, email: '' }], ['e-mail invalide', { ...OK, email: 'a@b' }], ['e-mail avec apostrophe', { ...OK, email: "a'b@x.com" }], ['nom non texte', { ...OK, name: 42 }]]) {
    await t(`${label} refusé (400), sans appel à Airtable`, async () => { const f = fake(resp(200)); assert.equal((await run(ev({}, body), f)).statusCode, 400); assert.equal(f.calls.length, 0); });
  }
  await t('champ piège rempli : 200 sans appel à Airtable', async () => { const f = fake(resp(200)); const r = await run(ev({}, { ...OK, website: 'http://spam' }), f); assert.equal(r.statusCode, 200); assert.equal(f.calls.length, 0); });
  await t('configuration absente (500)', async () => assert.equal((await run(ev(), fake(resp(200)), {})).statusCode, 500));
  await t('table de contact absente (500)', async () => assert.equal((await run(ev(), fake(resp(200)), { ...ENV, AIRTABLE_TABLE_CONTACT: '' })).statusCode, 500));
  await t('identifiant de base invalide (500)', async () => assert.equal((await run(ev(), fake(resp(200)), { ...ENV, AIRTABLE_BASE_ID: 'x/../y' })).statusCode, 500));
  await t('demande valide : une écriture vers la bonne table avec toutes les colonnes', async () => {
    const f = fake(resp(200)); const r = await run(ev(), f); assert.equal(r.statusCode, 200); assert.equal(f.calls.length, 1);
    const c = f.calls[0]; assert.equal(c.url, 'https://api.airtable.com/v0/appABC123/tblCONTACT1'); assert.equal(c.opts.method, 'POST'); assert.equal(c.opts.headers.Authorization, 'Bearer patTEST.secret');
    const b = JSON.parse(c.opts.body); assert.equal(b.typecast, true); const fl = b.records[0].fields;
    assert.equal(fl['Nom'], 'Jean Dupont'); assert.equal(fl['Email'], 'jean@example.com'); assert.equal(fl['Société'], 'Atelier Dupont'); assert.equal(fl['Profil'], 'Architecte');
    assert.equal(fl['Message'], 'Bonjour, je souhaite un chiffrage.'); assert.equal(fl['Statut'], 'Nouveau'); assert.equal(fl['Origine'], 'Formulaire de contact scanideal.com');
    assert.ok(!isNaN(Date.parse(fl['Date'])));
  });
  await t('société et profil facultatifs : colonnes omises', async () => {
    const f = fake(resp(200)); await run(ev({}, { name: 'A', email: 'a@x.fr', message: 'm' }), f); const fl = JSON.parse(f.calls[0].opts.body).records[0].fields;
    assert.ok(!('Société' in fl) && !('Profil' in fl));
  });
  await t('textes tronqués aux longueurs maximales', async () => {
    const f = fake(resp(200)); await run(ev({}, { ...OK, message: 'm'.repeat(9000), name: 'n'.repeat(500) }), f); const fl = JSON.parse(f.calls[0].opts.body).records[0].fields;
    assert.equal(fl['Message'].length, 5000); assert.equal(fl['Nom'].length, 200);
  });
  await t('Airtable refuse : 502 sans fuite de détails', async () => { const r = await run(ev(), fake(resp(422))); assert.equal(r.statusCode, 502); assert.ok(!/secret|UNKNOWN|patTEST|status/.test(r.body)); });
  await t('réseau en échec : 502', async () => assert.equal((await run(ev(), fake(new Error('réseau')))).statusCode, 502));
  console.log(`\n${n} tests réussis.`);
})();
