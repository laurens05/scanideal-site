/* Inscription à la newsletter : enregistre l'adresse e-mail dans une table Airtable.
   Appelée par le formulaire du pied de page : POST /.netlify/functions/newsletter  {"email": "...", "website": ""}

   Variables d'environnement à définir dans Netlify (Project configuration > Environment variables), jamais dans le code :
     AIRTABLE_TOKEN        jeton d'accès personnel Airtable (droits data.records:read et data.records:write, limité à UNE base)
     AIRTABLE_BASE_ID      identifiant de la base (commence par « app »)
     AIRTABLE_TABLE        nom ou identifiant (« tbl… ») de la table
   Optionnelles (le nom doit correspondre exactement à une colonne existante de la table) :
     AIRTABLE_FIELD_EMAIL  colonne de l'adresse e-mail (défaut : Email)
     AIRTABLE_FIELD_SOURCE colonne « Source » : reçoit « scanideal.com »
     AIRTABLE_FIELD_DATE   colonne de la date et heure d'inscription (type date avec heure)
     AIRTABLE_FIELD_CONSENT colonne de la preuve de consentement : reçoit le texte affiché sous le formulaire */
const API = 'https://api.airtable.com/v0';
const ALLOWED_ORIGINS = ['https://scanideal.com', 'https://www.scanideal.com'];
const EMAIL_RE = /^[A-Za-z0-9.!#$%&*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;
const CONSENT_TEXT = 'En vous inscrivant, vous consentez à recevoir les nouveautés de Scanideal. Désinscription à tout moment : info@scanideal.com.';

const reply = (status, body) => ({ statusCode: status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
const safeName = s => typeof s === 'string' && s.length > 0 && s.length <= 100 && !/[{}'"\\\n\r]/.test(s);

async function call(url, opts, timeoutMs = 8000) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), timeoutMs);
  try { return await fetch(url, { ...opts, signal: ctl.signal }); } finally { clearTimeout(t); }
}

const handle = async (event, deps) => {
  deps = deps || {};                                                          // injection pour les tests uniquement
  const doFetch = deps.fetch || call;
  const env = deps.env || process.env;
  if (event.httpMethod !== 'POST') return reply(405, { ok: false, error: 'method' });
  const origin = event.headers && (event.headers.origin || event.headers.Origin);
  if (origin && !ALLOWED_ORIGINS.includes(origin) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin)) return reply(403, { ok: false, error: 'origin' });
  if ((event.body || '').length > 2000) return reply(413, { ok: false, error: 'size' });
  let data;
  try { data = JSON.parse(event.body || '{}'); } catch (e) { return reply(400, { ok: false, error: 'json' }); }
  if (data.website) return reply(200, { ok: true });                       // champ piège rempli : robot, on répond « ok » sans rien enregistrer
  const email = typeof data.email === 'string' ? data.email.trim() : '';
  if (email.length > 254 || !EMAIL_RE.test(email)) return reply(400, { ok: false, error: 'email' });

  const token = env.AIRTABLE_TOKEN, base = env.AIRTABLE_BASE_ID, table = env.AIRTABLE_TABLE;
  const fEmail = env.AIRTABLE_FIELD_EMAIL || 'Email';
  if (!token || !/^app[A-Za-z0-9]+$/.test(base || '') || !table || !safeName(fEmail)) { console.error('newsletter: configuration Airtable absente ou invalide'); return reply(500, { ok: false, error: 'config' }); }
  const url = `${API}/${encodeURIComponent(base)}/${encodeURIComponent(table)}`;
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

  try {
    // Déjà inscrit ? (la recherche ne bloque pas l'inscription si elle échoue)
    try {
      const formula = `LOWER({${fEmail}})='${email.toLowerCase().replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`;
      const r = await doFetch(`${url}?maxRecords=1&fields%5B%5D=${encodeURIComponent(fEmail)}&filterByFormula=${encodeURIComponent(formula)}`, { headers });
      if (r.ok) { const j = await r.json(); if (j.records && j.records.length) return reply(200, { ok: true, already: true }); }
    } catch (e) { /* on continue */ }

    const fields = { [fEmail]: email };
    if (safeName(env.AIRTABLE_FIELD_SOURCE)) fields[env.AIRTABLE_FIELD_SOURCE] = 'scanideal.com';
    if (safeName(env.AIRTABLE_FIELD_DATE)) fields[env.AIRTABLE_FIELD_DATE] = new Date().toISOString();
    if (safeName(env.AIRTABLE_FIELD_CONSENT)) fields[env.AIRTABLE_FIELD_CONSENT] = CONSENT_TEXT;
    const res = await doFetch(url, { method: 'POST', headers, body: JSON.stringify({ records: [{ fields }] }) });
    if (!res.ok) { console.error('newsletter: Airtable a répondu', res.status); let d = ''; try { const j = await res.json(); d = String((j && j.error && (j.error.message || j.error.type || j.error)) || '').slice(0, 200); } catch (x) {} return reply(502, { ok: false, error: 'upstream', status: res.status, detail: d }); } // DIAGNOSTIC TEMPORAIRE
    return reply(200, { ok: true });
  } catch (e) {
    console.error('newsletter: appel Airtable impossible', e && e.name);
    return reply(502, { ok: false, error: 'upstream' });
  }
};

// Signature à 2 paramètres obligatoire (Node 24 : un 3e paramètre est pris pour un callback et fait planter la fonction)
exports.handler = async (event, context) => handle(event);
exports.handle = handle;
