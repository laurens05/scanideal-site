/* Demande de contact : enregistre la demande dans une table Airtable.
   Appelée par le formulaire de la page Contact : POST /.netlify/functions/contact
   Corps JSON : {"name","email","company","profile","message","website":""}  (« website » = champ piège anti-robots)

   Variables d'environnement à définir dans Netlify (Project configuration > Environment variables), jamais dans le code :
     AIRTABLE_TOKEN          jeton d'accès personnel Airtable (même jeton que la newsletter)
     AIRTABLE_BASE_ID        identifiant de la base (commence par « app »)
     AIRTABLE_TABLE_CONTACT  nom ou identifiant (« tbl… ») de la table des demandes de contact

   Colonnes attendues dans la table (noms exacts) :
     Nom, Email, Société, Profil, Message, Date, Statut, Origine
   « Statut » reçoit « Nouveau » et « Origine » reçoit « Formulaire de contact scanideal.com ».
   Si une colonne manque, Airtable refuse l'écriture : le formulaire se replie alors sur Netlify Forms (aucune demande perdue). */
const API = 'https://api.airtable.com/v0';
const ALLOWED_ORIGINS = ['https://scanideal.com', 'https://www.scanideal.com'];
const EMAIL_RE = /^[A-Za-z0-9.!#$%&*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;

const F = { name: 'Nom', email: 'Email', company: 'Société', profile: 'Profil', message: 'Message', date: 'Date', status: 'Statut', origin: 'Origine' };
const STATUS_NEW = 'Nouveau';
const ORIGIN = 'Formulaire de contact scanideal.com';

const reply = (status, body) => ({ statusCode: status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
const str = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');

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
  if ((event.body || '').length > 12000) return reply(413, { ok: false, error: 'size' });
  let data;
  try { data = JSON.parse(event.body || '{}'); } catch (e) { return reply(400, { ok: false, error: 'json' }); }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return reply(400, { ok: false, error: 'json' });
  if (data.website) return reply(200, { ok: true });                       // champ piège rempli : robot, on répond « ok » sans rien enregistrer

  const name = str(data.name, 200), email = str(data.email, 254), company = str(data.company, 200), profile = str(data.profile, 100), message = str(data.message, 5000);
  if (!name || !message || !EMAIL_RE.test(email)) return reply(400, { ok: false, error: 'invalid' });

  const token = env.AIRTABLE_TOKEN, base = env.AIRTABLE_BASE_ID, table = env.AIRTABLE_TABLE_CONTACT;
  if (!token || !/^app[A-Za-z0-9]+$/.test(base || '') || !table) { console.error('contact: configuration Airtable absente ou invalide'); return reply(500, { ok: false, error: 'config' }); }
  const url = `${API}/${encodeURIComponent(base)}/${encodeURIComponent(table)}`;
  const fields = { [F.name]: name, [F.email]: email, [F.message]: message, [F.date]: new Date().toISOString(), [F.status]: STATUS_NEW, [F.origin]: ORIGIN };
  if (company) fields[F.company] = company;
  if (profile) fields[F.profile] = profile;

  try {
    // typecast : crée l'option « Nouveau » / « Origine » si ces colonnes sont de type liste à choix unique
    const res = await doFetch(url, { method: 'POST', headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ records: [{ fields }], typecast: true }) });
    if (!res.ok) { console.error('contact: Airtable a répondu', res.status); let d = ''; try { const j = await res.json(); d = String((j && j.error && (j.error.message || j.error.type || j.error)) || '').slice(0, 200); } catch (x) {} return reply(502, { ok: false, error: 'upstream', status: res.status, detail: d }); } // DIAGNOSTIC TEMPORAIRE
    return reply(200, { ok: true });
  } catch (e) {
    console.error('contact: appel Airtable impossible', e && e.name);
    return reply(502, { ok: false, error: 'upstream' });
  }
};

// Signature à 2 paramètres obligatoire (Node 24 : un 3e paramètre est pris pour un callback et fait planter la fonction)
exports.handler = async (event, context) => handle(event);
exports.handle = handle;
