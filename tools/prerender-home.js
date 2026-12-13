#!/usr/bin/env node
/* Pré-rend le contenu de l'accueil dans « Scanideal v2.dc.html » pour les lecteurs qui n'exécutent pas JavaScript
   (robots d'IA, moteurs simples, navigateurs sans JS).
   Principe : l'application est chargée dans Chromium, le texte réellement affiché est relevé, puis écrit sous forme de HTML
   simple entre les repères PRERENDER:START et PRERENDER:END. Ce bloc est masqué pour les visiteurs avec JavaScript
   (l'application affiche le même contenu) et visible sans JavaScript.
   Usage (depuis la racine du dépôt) : python3 tools/gen-marques.py && node tools/prerender-home.js
   Dépendance : playwright (npm i playwright) avec Chromium installé. Option : --dry (affiche le bloc sans écrire). */
const fs = require('fs'), path = require('path'), http = require('http');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..');
const FILE = path.join(ROOT, 'Scanideal v2.dc.html');
const DRY = process.argv.includes('--dry');
const fix = s => s.replace(/\b1 pièces\b/g, '1 pièce');
const esc = s => fix(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.txt': 'text/plain', '.xml': 'application/xml' };

function serve() {
  return new Promise(res => {
    const srv = http.createServer((req, rsp) => {
      let u = decodeURIComponent(req.url.split('?')[0]); if (u === '/') u = '/Scanideal v2.dc.html';
      let f = path.join(ROOT, u); if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
      if (!f.startsWith(ROOT) || !fs.existsSync(f)) { rsp.writeHead(404); return rsp.end(); }
      rsp.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(rsp);
    }).listen(0, '127.0.0.1', () => res(srv));
  });
}

async function extract(url) {
  const browser = await chromium.launch(); const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await page.goto(url, { waitUntil: 'load' }); await page.waitForTimeout(6000);
  for (let i = 0; i < 14; i++) { await page.mouse.wheel(0, 1800); await page.waitForTimeout(200); }
  await page.waitForTimeout(1200);
  const blocks = await page.evaluate(() => {
    const root = document.querySelector('#dc-root'); if (!root) return null;
    const vis = e => { for (let x = e; x && x !== root; x = x.parentElement) { const s = getComputedStyle(x); if (s.display === 'none' || s.visibility === 'hidden') return false; } return true; };
    const pieces = e => { const out = []; const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let n;
      while ((n = w.nextNode())) { const t = n.textContent.replace(/\s+/g, ' ').trim(); if (t && vis(n.parentElement)) out.push(t); } return out; };
    const SKIP = new Set(['Nouveau', '‹', '›']);
    const CTA = new Set(['Découvrir le catalogue', 'Prendre contact', 'Notre maison', 'Explorer le savoir-faire', 'Notre accompagnement', 'Toutes les marques', 'Voir tout le catalogue', 'Tous les articles']);
    const res = []; const seen = new Set();
    const push = b => { const k = b.t + '|' + (b.text || b.parts.join('¦')); if (!seen.has(k)) { seen.add(k); res.push(b); } };
    const h1 = [...root.querySelectorAll('h1')].find(h => h.textContent.trim() && vis(h));
    if (h1) { push({ t: 'h1', text: h1.textContent.replace(/\s+/g, ' ').trim() }); const p = [...root.querySelectorAll('p')].find(x => h1.compareDocumentPosition(x) & 4 && x.textContent.trim() && vis(x)); if (p) push({ t: 'p', text: p.textContent.replace(/\s+/g, ' ').trim() }); }
    for (const sec of root.querySelectorAll('section')) {
      if (!sec.querySelector('h2') || !vis(sec)) continue;
      for (const e of sec.querySelectorAll('h2,h3,p,button')) {
        if (!vis(e)) continue;
        if (e.tagName === 'BUTTON') { if (e.parentElement.closest('button')) continue; const ps = pieces(e).filter(t => !SKIP.has(t)); if (!ps.length || ps.every(t => CTA.has(t))) continue; push({ t: 'li', parts: ps }); }
        else { const t = e.textContent.replace(/\s+/g, ' ').trim(); if (t) push({ t: e.tagName.toLowerCase(), text: t }); }
      }
    }
    return res;
  });
  await browser.close(); return blocks;
}

function build(blocks) {
  const brandLinks = {};
  const idx = fs.readFileSync(path.join(ROOT, 'marques/index.html'), 'utf8');
  for (const m of idx.matchAll(/<a href="(\/marques\/[a-z-]+\/)"[^>]*>(?:<img[^>]*>)?<h3>([^<]+)<\/h3>/g)) brandLinks[m[2].replace(/&amp;/g, '&')] = m[1];
  const productLinks = {};
  for (const b of fs.readdirSync(path.join(ROOT, 'marques'), { withFileTypes: true })) {
    if (!b.isDirectory()) continue;
    for (const p of fs.readdirSync(path.join(ROOT, 'marques', b.name), { withFileTypes: true })) {
      const f = path.join(ROOT, 'marques', b.name, p.name, 'index.html'); if (!p.isDirectory() || !fs.existsSync(f)) continue;
      const m = fs.readFileSync(f, 'utf8').match(/<h1>([^<]+)<\/h1>/); if (m) productLinks[m[1].replace(/&amp;/g, '&').replace(/&#x27;/g, "'")] = `/marques/${b.name}/${p.name}/`;
    }
  }
  const src = fs.readFileSync(FILE, 'utf8'); const ld = src.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/);
  const org = ld ? (JSON.parse(ld[1])['@graph'] || []).find(x => x['@type'] === 'Organization') : null;
  const out = []; let list = [];
  const flush = () => { if (list.length) { out.push('<ul>' + list.join('') + '</ul>'); list = []; } };
  for (const b of blocks) {
    if (b.t === 'li') {
      const p = b.parts; let html;
      const link = p.length === 2 ? brandLinks[p[0]] : null;
      if (link) html = `<a href="${link}">${esc(p[0])}</a>` + (p[1] ? ' : ' + esc(p.slice(1).join(', ')) : '');
      else if (p.length === 3) html = (productLinks[p[1]] ? `<a href="${productLinks[p[1]]}">${esc(p[1])}</a>` : esc(p[1])) + ` (${esc(p[0])}, ${esc(p[2])})`;
      else if (p[1] === '·') { const [cat, , date, title, ...rest] = p; html = `${esc(title || '')} (${esc(cat)}, ${esc(date)})` + (rest.length ? ' : ' + esc(rest.join(' ')) : ''); }
      else html = esc(p.join(' — '));
      list.push('<li>' + html + '</li>');
    } else { flush(); out.push(`<${b.t}>${esc(b.text)}</${b.t}>`); }
  }
  flush();
  out.push('<h2>Contact</h2>');
  if (org) out.push(`<p>${esc(org.legalName || org.name)}, ${esc(org.address.streetAddress)}, ${esc(org.address.postalCode)} ${esc(org.address.addressLocality)}. Téléphone : ${esc(org.telephone.replace(/^\+33(\d)(\d{2})(\d{2})(\d{2})(\d{2})$/, '0$1 $2 $3 $4 $5'))}. E-mail : <a href="mailto:${esc(org.email)}">${esc(org.email)}</a>.</p>`);
  out.push('<p><a href="/marques/">Les marques</a> · <a href="/catalogue/">Catalogue</a> · <a href="/contact/">Contact</a> · <a href="/mentions-legales/">Mentions légales</a></p>');
  return '<!-- PRERENDER:START : bloc généré par tools/prerender-home.js, ne pas modifier à la main -->\n<div id="prerender">\n' + out.join('\n') + '\n</div>\n<!-- PRERENDER:END -->';
}

(async () => {
  const srv = await serve(); const port = srv.address().port;
  const blocks = await extract(`http://127.0.0.1:${port}/`); srv.close();
  if (!blocks || blocks.length < 10) { console.error('Extraction vide ou trop courte : accueil non rendu ?'); process.exit(1); }
  const block = build(blocks);
  if (/\{\{/.test(block)) { console.error('Variables de gabarit {{ }} dans le bloc : abandon'); process.exit(1); }
  if (DRY) { console.log(block); return; }
  let s = fs.readFileSync(FILE, 'utf8');
  const re = /<!-- PRERENDER:START[\s\S]*?<!-- PRERENDER:END -->/;
  if (re.test(s)) s = s.replace(re, () => block);
  else { const m = s.match(/<noscript>[\s\S]*?<\/noscript>/); if (!m) { console.error('Ni repères PRERENDER ni bloc <noscript> à remplacer'); process.exit(1); } s = s.replace(m[0], () => block); }
  fs.writeFileSync(FILE, s); console.log('Bloc pré-rendu écrit :', blocks.length, 'éléments,', block.length, 'octets');
})();
