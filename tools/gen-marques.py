#!/usr/bin/env python3
"""Génère les pages statiques /marques/<slug>/ (SEO) à partir des données du site.
Usage : python3 tools/gen-marques.py   (depuis la racine du dépôt)
Relancer après toute modification des marques ou des produits dans « Scanideal v2.dc.html »."""
import json, os, re, subprocess, html, tempfile, datetime, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://scanideal.com"
tmp = tempfile.mktemp(suffix=".json")
subprocess.check_call(["node", os.path.join(ROOT, "tools/extract-data.js"), os.path.join(ROOT, "Scanideal v2.dc.html"), tmp], stdout=subprocess.DEVNULL)
data = json.load(open(tmp, encoding="utf-8")); os.remove(tmp)
brands, products = data["brands"], data["products"]
SLUG = {"fredericia":"fredericia","naver":"naver-collection","loca":"loca","cph":"cph-lighting","rye":"rye-sleep","viacph":"via-copenhagen","savir":"savir-design"}
e = lambda t: html.escape(t, quote=False)
ea = lambda t: html.escape(t, quote=True)
def url(p): return p if p.startswith("http") else "/" + p.lstrip("/")
def og_image(b):
    if b["img"].startswith("http") and b.get("gallery"): return absu(b["gallery"][1 if len(b["gallery"]) > 1 else 0]["src"])
    return absu(b["img"])
def absu(p): return p if p.startswith("http") else SITE + "/" + p.lstrip("/")
TITLES = {
 "fredericia": "Fredericia en France | Mobilier design danois | Scanideal",
 "naver": "Naver Collection en France | Bois massif danois | Scanideal",
 "loca": "Loca en France | Patères, miroirs et rangements | Scanideal",
 "cph": "CPH Lighting en France | Luminaires danois | Scanideal",
 "rye": "Rye Sleep en France | Lits et literie danois | Scanideal",
 "viacph": "VIA Copenhagen en France | Mobilier d'art danois | Scanideal",
 "savir": "Savir Design en France | Mobilier collectif | Scanideal",
}
def meta_desc(b):
    pre = f"{b['name']} en France, représentée par Scanideal : "
    out = pre
    for sent in re.split(r"(?<=[a-zà-ÿ0-9)][.!?])\s+", b["desc"].strip()):
        cand = (out + " " + sent) if out != pre else pre + sent
        if len(cand) > 158: break
        out = cand
    if out == pre:  # première phrase trop longue : coupe à la dernière virgule avant la limite
        cut = (pre + b["desc"])[:157].rsplit(",", 1)[0] if "," in (pre + b["desc"])[:157] else (pre + b["desc"])[:157].rsplit(" ", 1)[0]
        out = cut.rstrip(",;:.") + "."
    return out

CSS = """body{margin:0;background:#F4F0E9;color:#1C1B19;font-family:'Hanken Grotesk',sans-serif;-webkit-font-smoothing:antialiased}
*{box-sizing:border-box}a{color:#1C1B19;text-decoration:underline;text-underline-offset:3px}a:hover{color:#7D5C36}
.w{max-width:1440px;margin:0 auto;padding:0 clamp(20px,4vw,56px)}
header{padding:22px 0;border-bottom:1px solid rgba(28,27,25,.14)}header .w{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}
header img{height:34px;display:block;mix-blend-mode:multiply}nav{display:flex;gap:28px;font-size:12px;letter-spacing:.16em;text-transform:uppercase}nav a{text-decoration:none}
.eyebrow{font-size:12px;letter-spacing:.28em;text-transform:uppercase;color:#6B655C;margin:0 0 18px}
h1,h2,h3{font-family:'Newsreader',serif;font-weight:300;margin:0}h1{font-size:clamp(46px,6.4vw,96px);line-height:.98;letter-spacing:-.02em}
h2{font-size:clamp(28px,3vw,40px);line-height:1.1;margin-bottom:28px}h3{font-weight:400;font-size:22px;margin:0 0 8px}
.lead{font-family:'Newsreader',serif;font-style:italic;font-size:clamp(22px,2.4vw,30px);color:#6B655C;margin:24px 0 0}
.hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:clamp(32px,6vw,96px);align-items:center;padding:clamp(48px,7vw,96px) 0 0}
.hero img{width:100%;height:auto;display:block;background:#EAE4DA}p{font-size:17px;line-height:1.7;color:#4A453E;margin:0 0 16px}
section{padding-top:clamp(56px,8vw,112px)}.btn{display:inline-block;margin-top:12px;padding:15px 28px;background:#1C1B19;color:#F4F0E9;text-decoration:none;font-size:12px;letter-spacing:.2em;text-transform:uppercase}.btn:hover{color:#F4F0E9;background:#7D5C36}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:36px 48px}.grid>div{border-top:1px solid #1C1B19;padding-top:20px}
.grid p{font-size:15px;line-height:1.65}.big{font-family:'Newsreader',serif;font-size:38px;font-weight:300;display:block;margin-bottom:6px}
.plist{columns:3 260px;column-gap:48px;margin:0;padding:0;list-style:none;font-size:15px;line-height:1.7;color:#4A453E}.plist li{break-inside:avoid;padding:2px 0}.plist small{color:#6B655C}
.cat{margin:28px 0 10px;font-size:12px;letter-spacing:.22em;text-transform:uppercase;color:#6B655C}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:20px}.gal figure{margin:0}.gal img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:#EAE4DA}.gal figcaption{font-size:13px;color:#6B655C;margin-top:8px;line-height:1.5}
.tl{display:grid;gap:22px;max-width:820px}.tl div{display:grid;grid-template-columns:110px 1fr;gap:20px}.tl b{font-family:'Newsreader',serif;font-weight:400;font-size:24px}.tl p{margin:0;font-size:15px}
.chips{display:flex;flex-wrap:wrap;gap:10px 22px;font-size:14px;margin:0;padding:0;list-style:none}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:900px;font-size:14px;line-height:1.55}caption{caption-side:top;text-align:left;font-size:13px;color:#6B655C;padding:0 0 14px}th,td{border-top:1px solid rgba(28,27,25,.14);padding:14px 18px 14px 0;vertical-align:top;text-align:left}thead th{border-top:0;border-bottom:1px solid #1C1B19;font-weight:500;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#6B655C}tbody th{font-family:'Newsreader',serif;font-weight:400;font-size:19px}td.n{white-space:nowrap}.bc{font-size:12px;letter-spacing:.06em;color:#6B655C;padding:20px 0 0}.bc a{color:#6B655C}.dl{display:grid;grid-template-columns:minmax(120px,210px) 1fr;gap:12px 28px;font-size:15px;line-height:1.65;margin:0;max-width:900px}.dl dt{color:#6B655C;font-size:12px;letter-spacing:.18em;text-transform:uppercase;padding-top:3px}.dl dd{margin:0}.btn.alt{background:none;color:#1C1B19;border:1px solid #1C1B19}.btn.alt:hover{background:#1C1B19;color:#F4F0E9}
footer{margin-top:clamp(40px,5vw,64px);padding:clamp(28px,3.5vw,44px) 0 24px;background:linear-gradient(180deg,#F4F0E9 0%,#FBF9F5 32%,#E4DCCF 100%);font-size:14px;line-height:1.8;color:#4A453E}footer .w{display:flex;gap:40px;flex-wrap:wrap;justify-content:space-between}"""

def page(inner, title, desc, canon, og_img, jsonld, og_alt="", robots="index, follow, max-image-preview:large"):
    head_seo = (f"""<link rel="canonical" href="{canon}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Scanideal">
<meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{ea(title)}">
<meta property="og:description" content="{ea(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{og_img}">
<meta name="twitter:card" content="summary_large_image">
""" if canon else "")
    ld_block = (f"""<script type="application/ld+json">
{json.dumps(jsonld, ensure_ascii=False, indent=1)}
</script>
""" if jsonld else "")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{ea(desc)}">
<meta name="robots" content="{robots}">
{head_seo}<link rel="preload" href="/fonts/newsreader-latin-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/hanken-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/fonts/fonts.css">
<style>{CSS}</style>
{ld_block}</head>
<body>
<header><div class="w"><a href="/"><img src="/assets/scanideal-logo.png" alt="Scanideal"></a>
<nav aria-label="Navigation principale"><a href="/">Accueil</a><a href="/marques/">Les marques</a><a href="/catalogue/">Catalogue</a><a href="/contact/">Contact</a></nav></div></header>
<main>
{inner}
</main>
<footer><div class="w">
<div>Scanideal SARL, 100 rue Grande, 77430 Champagne-sur-Seine<br>Tél. 06 76 77 55 33 · <a href="mailto:info@scanideal.com">info@scanideal.com</a><br>SIREN 489 193 987, RCS Melun · Zone d'intervention : France entière</div>
<div><a href="/catalogue/">Catalogue</a> · <a href="/contact/">Contact</a> · <a href="/mentions-legales/">Mentions légales</a><br>Les marques : {" · ".join(f'<a href="/marques/{SLUG[b["id"]]}/">{e(b["name"])}</a>' for b in brands)}</div>
</div></footer>
</body>
</html>
"""

# Accroches « citables » (blocs autonomes de 130 à 170 mots), rédigées à partir des données du catalogue.
ACCROCHES = json.load(open(os.path.join(ROOT, "tools/accroches-marques.json"), encoding="utf-8"))
ORG = {"@id": SITE + "/#organization"}
SAMPLES = "Depuis la page Contact : décrivez votre besoin. Scanideal établit un chiffrage et, si cela est pertinent pour votre projet, peut fournir des échantillons, puis suit le projet avec le fabricant jusqu'à l'installation."
def brand_faq(b, n):
    n_ = b["name"]
    qa = [(f"Qui représente {n_} en France ?", f"Scanideal, agent commercial de {n_} en France, basé à Champagne-sur-Seine (77). Nous intervenons dans toute la France auprès des revendeurs, architectes d'intérieur et collectivités."),
          (f"Quelles pièces {n_} Scanideal présente-t-il ?", f"{n} pièce{'s' if n > 1 else ''} au catalogue : {b['cats'].rstrip('.')[:1].lower() + b['cats'].rstrip('.')[1:]}."),
          (f"Comment obtenir un chiffrage {n_} ?", SAMPLES)]
    g = (b.get("facts") or {}).get("guarantee")
    if g and " : " in g: qa.append((f"Quelle garantie offre {n_} ?", g.split(" : ", 1)[1].strip()))
    return qa
def brand_page(b):
    slug = SLUG[b["id"]]; canon = f"{SITE}/marques/{slug}/"
    prods = [p for p in products if p["brand"] == b["id"]]
    cats = {}
    for p in prods: cats.setdefault(p["cat"], []).append(p)
    h = []
    h.append(f'''<div class="w"><div class="hero"><div><p class="eyebrow">Marque représentée en France</p><h1>{e(b["name"])}</h1><p class="lead">{e(b["tagline"])}</p>
<p style="margin-top:32px">{e(b["desc"])}</p><p><strong style="font-weight:500">Gamme :</strong> {e(b["cats"])}</p>
<a class="btn" href="/">Ouvrir le catalogue interactif</a> <a class="btn" style="background:none;color:#1C1B19;border:1px solid #1C1B19" href="/contact/">Nous contacter</a></div>
<img src="{ea(url(b["img"]))}" alt="{ea(b["name"])}, {ea(b["tagline"].lower())}" width="1400" height="1050" fetchpriority="high"></div></div>''')
    cite = ACCROCHES.get(b["id"])
    if cite:
        h.append(f'<div class="w"><section><h2>Qui est {e(b["name"])} ?</h2><p style="max-width:820px">{e(cite["p"])}</p></section></div>')
    st = b.get("story")
    if st:
        h.append(f'<div class="w"><section><h2>{e(st["title"])}</h2><p style="max-width:820px">{e(st["lead"])}</p>')
        if st.get("quote"): h.append(f'<p style="max-width:820px;font-family:\'Newsreader\',serif;font-style:italic;font-size:22px;color:#1C1B19">« {e(st["quote"]["t"])} »<br><small style="font-family:\'Hanken Grotesk\';font-style:normal;font-size:13px;color:#6B655C">{e(st["quote"]["by"])}</small></p>')
        h.append('<div class="tl">' + "".join(f'<div><b>{e(x["y"])}</b><p>{e(x["t"])}</p></div>' for x in st.get("timeline", [])) + '</div></section></div>')
        if st.get("topics"):
            h.append('<div class="w"><section><div class="grid">' + "".join(f'<div><h3>{e(x["t"])}</h3><p>{e(x["p"])}</p></div>' for x in st["topics"]) + '</div></section></div>')
    f = b.get("facts")
    if f:
        h.append(f'<div class="w"><section><h2>{e(f["title"])}</h2><div class="grid">' + "".join(f'<div><span class="big">{e(x["v"])}</span><p>{e(x["l"])}</p></div>' for x in f["items"]) + '</div>')
        if f.get("guarantee"): h.append(f'<p style="margin-top:32px;max-width:820px"><strong style="font-weight:500">{e(f["guarantee"].split(" : ",1)[0])} :</strong> {e(f["guarantee"].split(" : ",1)[1])}</p>')
        if f.get("src"): h.append(f'<p style="font-size:13px;color:#6B655C">{e(f["src"])}</p>')
        h.append('</section></div>')
    if b.get("awards"):
        h.append('<div class="w"><section><h2>Distinctions</h2><ul class="chips">' + "".join(f'<li>{e(a["alt"])}</li>' for a in b["awards"]) + '</ul></section></div>')
    de = e(("de " if b["name"][0] not in "AEIOUY" else "d’") + b["name"])
    h.append(f'<div class="w"><section><h2>' + (f'La pièce {de} que nous présentons' if len(prods) == 1 else f'Les {len(prods)} pièces {de} que nous présentons') + '</h2>')
    for c, ps in cats.items():
        h.append(f'<div class="cat">{e(c)}</div><ul class="plist">' + "".join(f'<li><a href="{prod_url(p)}">{e(p["name"])}</a>' + (f' <small>· {e(p["designer"])}</small>' if p.get("designer") else "") + '</li>' for p in ps) + '</ul>')
    h.append('<p style="margin-top:32px">Finitions, dimensions et photos de chaque pièce sont disponibles dans le <a href="/">catalogue interactif</a>.</p></section></div>')
    gal = b.get("gallery") or []
    if gal:
        h.append('<div class="w"><section><h2>En situation</h2><div class="gal">' + "".join(f'<figure><img src="{ea(url(g["src"]))}" alt="{ea(g["cap"])}" loading="lazy" width="800" height="600"><figcaption>{e(g["cap"])}</figcaption></figure>' for g in gal[:6]) + '</div></section></div>')
    qa = brand_faq(b, len(prods))
    h.append('<div class="w"><section><h2>Questions fréquentes</h2>' + "".join(f'<h3>{e(q)}</h3><p>{e(a)}</p>' for q, a in qa) + '</section></div>')
    h.append('''<div class="w"><section><h2>Un projet avec cette marque ?</h2><p style="max-width:720px">Scanideal présente les collections, conseille sur les finitions, établit les chiffrages et, si cela est pertinent pour votre projet, peut fournir des échantillons, puis suit chaque projet avec le fabricant jusqu'à l'installation, partout en France.</p><a class="btn" href="/contact/">Parlons de votre projet</a></section></div>''')
    title = TITLES[b["id"]]
    desc = meta_desc(b)
    img = og_image(b)
    jl = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "dateModified": DM, "@id": canon, "url": canon, "name": title, "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": SITE + "/#website"}, "about": {"@id": canon + "#brand"}, "breadcrumb": {"@id": canon + "#breadcrumb"}, "primaryImageOfPage": img},
        {"@type": "Brand", "@id": canon + "#brand", "name": b["name"], "description": (ACCROCHES.get(b["id"]) or {}).get("p", b["desc"]), "slogan": b["tagline"], "url": canon, "image": img},
        {"@type": "FAQPage", "@id": canon + "#faq", "inLanguage": "fr-FR", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]},
        {"@type": "BreadcrumbList", "@id": canon + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Les marques", "item": SITE + "/marques/"},
            {"@type": "ListItem", "position": 3, "name": b["name"], "item": canon}]},
    ]}
    return slug, page("\n".join(h), title, desc, canon, img, jl)

COMPARATIF = json.load(open(os.path.join(ROOT, "tools/comparatif-marques.json"), encoding="utf-8"))
BESOINS = [("pour équiper un projet collectif (écoles, bureaux, lieux publics)", "savir"), ("pour une chambre", "rye"), ("pour l'éclairage", "cph"),
           ("pour une entrée (patères, rangements)", "loca"), ("pour des tables, buffets et bureaux en bois massif", "naver"),
           ("pour des classiques du design danois (chaises, fauteuils, canapés)", "fredericia"), ("pour une pièce à la frontière de l'art et du design", "viacph")]

def comparatif_html():
    bymap = {b["id"]: b for b in brands}
    rows = ""
    for b in brands:
        c = COMPARATIF[b["id"]]; n = len([p for p in products if p["brand"] == b["id"]])
        rows += (f'<tr><th scope="row"><a href="/marques/{SLUG[b["id"]]}/">{e(b["name"])}</a></th><td>{e(c["spec"])}</td><td class="n">{n}</td>'
                 f'<td>{e(c["mat"])}</td><td>{e(c["fab"])}</td><td>{e(c["note"])}</td></tr>')
    besoins = "".join(f'<li>{e(t[0].upper() + t[1:])} : <a href="/marques/{SLUG[k]}/">{e(bymap[k]["name"])}</a></li>' for t, k in BESOINS)
    return ('''<section><h2>Comparer les sept marques</h2><p style="max-width:820px">Ce tableau compare les sept marques représentées par Scanideal : leur spécialité, le nombre de pièces au catalogue, les matières, le lieu de fabrication et les points à retenir. Les informations viennent des fiches de chaque marque. Les prix et les délais ne sont pas publiés : ils sont communiqués sur demande, depuis la page Contact.</p>
<div class="tw"><table><caption>Comparatif des marques danoises représentées par Scanideal</caption><thead><tr><th scope="col">Marque</th><th scope="col">Spécialité</th><th scope="col">Pièces</th><th scope="col">Matières</th><th scope="col">Fabrication</th><th scope="col">À retenir</th></tr></thead><tbody>''' + rows + '''</tbody></table></div></section>
<section><h2>Quelle marque choisir selon le besoin ?</h2><ul class="plist" style="columns:1">''' + besoins + "</ul></section>")

def index_page():
    canon = SITE + "/marques/"
    cards = "".join(f'''<div><a href="/marques/{SLUG[b["id"]]}/" style="text-decoration:none"><img src="{ea(url(b["img"]))}" alt="{ea(b["name"])}" loading="lazy" width="800" height="600" style="width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:#EAE4DA;margin-bottom:16px"><h3>{e(b["name"])}</h3></a><p style="font-size:15px;margin:0 0 8px">{e(b["tagline"])}</p><p style="font-size:14px;color:#6B655C;margin:0">{len([p for p in products if p["brand"]==b["id"]])} pièces · {e(b["cats"])}</p></div>''' for b in brands)
    inner = f'''<div class="w"><section style="padding-top:clamp(48px,7vw,96px)"><p class="eyebrow">Les marques</p><h1>Sept maisons danoises</h1><p class="lead">Mobilier, luminaires et literie design, représentés en France par Scanideal.</p></section>
<section><h2>Les sept marques que nous représentons</h2><div class="grid">{cards}</div></section>
{comparatif_html()}</div>'''
    desc = "Les sept maisons danoises représentées en France par Scanideal : Fredericia, Naver Collection, Loca, CPH Lighting, VIA Copenhagen, Rye Sleep et Savir Design."
    title = "Les marques danoises représentées en France | Scanideal"
    jl = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "dateModified": DM, "@id": canon, "url": canon, "name": title, "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": SITE + "/#website"}},
        {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": b["name"], "url": f"{SITE}/marques/{SLUG[b['id']]}/"} for i, b in enumerate(brands)]},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Les marques", "item": canon}]}]}
    return page(inner, title, desc, canon, og_image(brands[0]), jl)

def _faq(qa):
    return {"@type": "FAQPage", "inLanguage": "fr-FR", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}

def _faq_html(qa):
    return '<section><h2>Questions fréquentes</h2>' + "".join(f'<h3>{e(q)}</h3><p>{e(a)}</p>' for q, a in qa) + '</section>'

def _plural(n, s, p=None): return f"{n} {s if n == 1 else (p or s + 's')}"

def catalogue_page():
    import collections
    canon = SITE + "/catalogue/"
    total = len(products)
    by_brand = collections.OrderedDict((b["id"], [p for p in products if p["brand"] == b["id"]]) for b in brands)
    cat_count = collections.Counter(p["cat"] for p in products)
    cat_brands = collections.defaultdict(collections.Counter)
    for p in products: cat_brands[p["cat"]][p["brand"]] += 1
    bname = {b["id"]: b["name"] for b in brands}
    skip = {x.lower() for x in bname.values()} | {"rye", "gramrode", "gm design", "cph lighting"}
    des = collections.Counter(re.sub(r",\s*\d{4}$", "", p.get("designer", "")) for p in products if p.get("designer"))
    top_des = [f"{d} ({n})" for d, n in des.most_common(30) if d.lower() not in skip][:5]
    brands_txt = ", ".join(f"{bname[k]} ({len(v)})" for k, v in by_brand.items())
    mc = [f"les {c.lower()} ({n})" for c, n in cat_count.most_common(5)]
    top_cats = ", ".join(mc[:-1]) + " et " + mc[-1]
    intro = (f"Le catalogue Scanideal rassemble {total} pièces de mobilier, de luminaires et de literie design de sept maisons danoises : {brands_txt}. "
             f"Les catégories les plus représentées sont {top_cats}. Parmi les designers les plus présents, on trouve {', '.join(top_des)}, avec le nombre de pièces entre parenthèses. "
             "Chaque fiche du catalogue interactif donne les finitions, les dimensions et les matières de la pièce. Les prix et les délais ne sont pas publiés : ils sont communiqués sur demande, depuis la page Contact. "
             "Scanideal, agent commercial de ces fabricants en France, établit les chiffrages et suit chaque projet avec la marque concernée.")
    cats_html = "".join(f'<div><h3>{e(c)}</h3><p>{_plural(n, "pièce")} : ' + ", ".join(f'{e(bname[k])} ({v})' for k, v in cat_brands[c].most_common()) + '.</p></div>' for c, n in cat_count.most_common())
    brand_blocks = []
    for b in brands:
        prods = by_brand[b["id"]]; cats = collections.Counter(p["cat"] for p in prods)
        chips = "".join(f"<li>{e(c)} <small>({k})</small></li>" for c, k in cats.items())
        brand_blocks.append(f'<div><h3><a href="/marques/{SLUG[b["id"]]}/" style="text-decoration:none">{e(b["name"])}</a></h3><p>{e(b["tagline"])}. {_plural(len(prods), "pièce")} au catalogue.</p><ul class="chips">{chips}</ul><p style="margin-top:16px"><a href="/marques/{SLUG[b["id"]]}/">Voir la fiche {e(b["name"])}</a></p></div>')
    news = [p for p in products if p.get("news")]
    news_html = "".join(f'<li><a href="{prod_url(p)}">{e(p["name"])}</a> <small>· {e(bname[p["brand"]])}' + (f', {e(re.sub(r",\s*\d{4}$", "", p["designer"]))}' if p.get("designer") else "") + '</small></li>' for p in news)
    steps = ["Recherchez une pièce ou un designer, ou filtrez par marque et par catégorie.",
             "Ouvrez la fiche d'une pièce pour voir ses finitions, ses dimensions et sa fiche technique.",
             "Choisissez la finition et ajoutez la pièce à votre sélection.",
             "Dans « Ma sélection », cliquez sur « Demander documentation et conditions » : la liste des pièces est reprise dans le message du formulaire de contact."]
    steps_html = "<ol>" + "".join(f"<li>{e(s)}</li>" for s in steps) + "</ol>"
    qa = [("Combien de pièces compte le catalogue Scanideal ?", f"Le catalogue compte {total} pièces de sept marques danoises : {brands_txt}."),
          ("Quelles catégories de produits le catalogue propose-t-il ?", "Il propose les catégories suivantes, avec le nombre de pièces : " + ", ".join(f"{c.lower()} ({n})" for c, n in cat_count.most_common()) + "."),
          ("Les prix sont-ils indiqués dans le catalogue ?", "Non. Les prix et les délais sont communiqués sur demande : décrivez votre besoin depuis la page Contact et Scanideal établit un chiffrage."),
          ("Comment demander un chiffrage pour plusieurs pièces ?", "Ajoutez les pièces à votre sélection dans le catalogue interactif, puis demandez la documentation et les conditions : la liste est reprise dans le message du formulaire de contact."),
          ("Quelles marques proposent des luminaires ou de la literie ?", f"Les luminaires sont ceux de CPH Lighting ({len(by_brand['cph'])} pièces). La literie et les lits sont ceux de Rye Sleep ({len(by_brand['rye'])} pièces).")]
    inner = f'''<div class="w"><section style="padding-top:clamp(48px,7vw,96px)"><p class="eyebrow">Catalogue</p><h1>Mobilier et luminaires design danois</h1><p class="lead">{total} pièces de sept maisons danoises, représentées en France par Scanideal.</p>
<a class="btn" href="/">Ouvrir le catalogue interactif</a></section>
<section><h2>Que contient le catalogue Scanideal ?</h2><p style="max-width:820px">{e(intro)}</p></section>
<section><h2>Le catalogue par catégorie</h2><div class="grid">{cats_html}</div></section>
<section><h2>Le catalogue par marque</h2><div class="grid">{"".join(brand_blocks)}</div></section>
<section><h2>Les nouveautés du catalogue</h2><p style="max-width:820px">{_plural(len(news), "pièce")} récemment ajoutée{"s" if len(news) > 1 else ""} :</p><ul class="plist">{news_html}</ul></section>
<section><h2>Comment utiliser le catalogue interactif ?</h2><div style="max-width:820px">{steps_html}</div></section>
{_faq_html(qa)}</div>'''
    title = "Catalogue mobilier et luminaires design danois | Scanideal"
    desc = f"Catalogue Scanideal : {total} pièces de mobilier, luminaires et literie design danois de sept maisons, par catégorie et par marque. Prix sur demande."
    jl = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "dateModified": DM, "@id": canon, "url": canon, "name": title, "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": SITE + "/#website"}},
        dict(_faq(qa), **{"@id": canon + "#faq"}),
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Catalogue", "item": canon}]}]}
    return page(inner, title, desc, canon, og_image(brands[0]), jl)

def contact_page():
    canon = SITE + "/contact/"
    qa = [("Comment contacter Scanideal ?", "Par e-mail à info@scanideal.com, par téléphone au 06 76 77 55 33, ou depuis le formulaire de contact du site (menu Contact). Scanideal est installée à Champagne-sur-Seine (77) et intervient dans toute la France."),
          ("Comment obtenir un chiffrage ou des échantillons ?", "Décrivez votre besoin (collections, finitions, échantillons, conditions revendeurs). Scanideal établit un chiffrage et, si cela est pertinent pour votre projet, peut fournir des échantillons, puis suit le projet avec le fabricant jusqu'à l'installation."),
          ("Les prix sont-ils publiés sur le site ?", "Non. Les prix et les délais sont communiqués sur demande, après une demande de chiffrage."),
          ("À qui s'adresse Scanideal ?", "Aux revendeurs (showrooms), aux architectes d'intérieur pour leurs projets résidentiels et contract, ainsi qu'aux collectivités et aux entreprises : éducation, bureaux et lieux publics."),
          ("Dans quelle zone Scanideal intervient-elle ?", "Scanideal intervient dans toute la France, depuis son siège de Champagne-sur-Seine, en Seine-et-Marne.")]
    steps = ["Vous décrivez votre besoin : collections, finitions, échantillons, conditions revendeurs.",
             "Scanideal présente les collections et conseille sur les finitions.",
             "Scanideal établit un chiffrage.",
             "Si cela est pertinent pour votre projet, des échantillons peuvent vous être fournis.",
             "Scanideal suit le projet avec le fabricant jusqu'à l'installation, partout en France."]
    intro = ("Pour contacter Scanideal, écrivez à info@scanideal.com ou appelez le 06 76 77 55 33. Scanideal SARL est l'agent commercial en France de sept maisons danoises de mobilier et de luminaires design : "
             + ", ".join(b["name"] for b in brands) + ". Elle s'adresse aux revendeurs, aux architectes d'intérieur, aux collectivités et aux entreprises, dans toute la France. "
             "Une demande peut porter sur une collection, une finition, un échantillon, un chiffrage ou les conditions revendeurs. Les prix et les délais ne sont pas publiés : ils sont communiqués sur demande. "
             "Scanideal répond personnellement à chaque demande.")
    brand_list = "".join(f'<li><a href="/marques/{SLUG[b["id"]]}/">{e(b["name"])}</a> : {e(b["tagline"])}</li>' for b in brands)
    inner = '''<div class="w"><section style="padding-top:clamp(48px,7vw,96px)"><p class="eyebrow">Contact</p><h1>Parlons de votre projet</h1><p class="lead">Un interlocuteur unique en France pour sept maisons danoises.</p>
<div class="grid" style="margin-top:48px"><div><h2 style="font-size:28px">Coordonnées</h2><p>Scanideal SARL<br>100 rue Grande<br>77430 Champagne-sur-Seine</p><p>Téléphone : <a href="tel:+33676775533">06 76 77 55 33</a><br>E-mail : <a href="mailto:info@scanideal.com">info@scanideal.com</a><br>Instagram : <a href="https://www.instagram.com/scanideal">@scanideal</a></p><p>Zone d'intervention : France entière.<br>SIREN 489 193 987, RCS Melun.</p></div>
<div><h2 style="font-size:28px">Écrire à Scanideal</h2><p>Décrivez votre besoin par e-mail ou par téléphone. Vous pouvez aussi utiliser le formulaire de contact : ouvrez le site et choisissez « Contact » dans le menu.</p><a class="btn" href="mailto:info@scanideal.com">Écrire à Scanideal</a> <a class="btn" style="background:none;color:#1C1B19;border:1px solid #1C1B19" href="/">Ouvrir le site</a></div></div></section>''' + f'''
<section><h2>Comment contacter Scanideal ?</h2><p style="max-width:820px">{e(intro)}</p></section>
<section><h2>Comment se déroule une demande ?</h2><div style="max-width:820px"><ol>{"".join(f"<li>{e(s)}</li>" for s in steps)}</ol></div></section>
<section><h2>Les marques représentées</h2><ul class="plist" style="columns:1">{brand_list}</ul><p style="margin-top:24px"><a href="/marques/">Voir toutes les marques</a> · <a href="/catalogue/">Parcourir le catalogue</a></p></section>
{_faq_html(qa)}</div>
''' + '<form name="newsletter" data-netlify="true" netlify-honeypot="bot-field" hidden><input name="email"><input name="bot-field"></form>\n<form name="contact" data-netlify="true" netlify-honeypot="bot-field" hidden><input name="name"><input name="email"><input name="company"><input name="profile"><textarea name="message"></textarea><input name="bot-field"></form>\n'
    title = "Contact Scanideal | Agent des marques danoises en France"
    desc = "Contactez Scanideal, agent commercial de sept maisons danoises de mobilier et luminaires en France : chiffrage, finitions, conditions revendeurs."
    jl = {"@context": "https://schema.org", "@graph": [
        {"@type": "ContactPage", "dateModified": DM, "@id": canon, "url": canon, "name": title, "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": SITE + "/#website"}, "about": ORG},
        dict(_faq(qa), **{"@id": canon + "#faq"}),
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Contact", "item": canon}]}]}
    return page(inner, title, desc, canon, og_image(brands[0]), jl)

def legal_page():
    canon = SITE + "/mentions-legales/"
    src = open(os.path.join(ROOT, "Scanideal v2.dc.html"), encoding="utf-8").read()
    a = src.index('<sc-if value="{{ isLegal }}"')
    b = src.index("</sc-if>", a)
    body = src[a:b].split(">", 1)[1]          # contenu de la vue, sans la balise sc-if
    assert "{{" not in body, "la vue Mentions légales contient des variables de gabarit"
    inner = '<div class="w">' + body + '</div>'
    title = "Mentions légales et données personnelles | Scanideal"
    desc = "Mentions légales de Scanideal SARL : éditeur, hébergeur, propriété intellectuelle, traitement des données personnelles, droits RGPD, cookies et services tiers."
    jl = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "dateModified": DM, "@id": canon, "url": canon, "name": title, "description": desc, "inLanguage": "fr-FR", "isPartOf": {"@id": SITE + "/#website"}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Mentions légales", "item": canon}]}]}
    return page(inner, title, desc, canon, og_image(brands[0]), jl)

def llms_txt():
    """llms.txt : guide pour les moteurs d'IA (https://llmstxt.org), généré à partir des données du catalogue."""
    n_all = len(products)
    lines = [
        "# Scanideal", "",
        "> Agent commercial en France de sept maisons danoises de mobilier et de luminaires design, pour revendeurs, architectes d'intérieur et collectivités.", "",
        "Scanideal SARL, basée à Champagne-sur-Seine (Seine-et-Marne), présente les collections, conseille sur les finitions, établit les chiffrages et suit chaque projet avec le fabricant jusqu'à l'installation, dans toute la France. Prix et délais sur demande.", "",
        "## Pages principales", "",
        f"- [Accueil]({SITE}/): présentation de Scanideal, des sept marques représentées, des nouveautés et des questions fréquentes.",
        f"- [Les marques]({SITE}/marques/): les sept maisons danoises représentées en France, avec leur gamme et leur nombre de pièces.",
        f"- [Catalogue]({SITE}/catalogue/): {n_all} pièces de mobilier, luminaires et literie, classées par marque et par catégorie.",
        f"- [Contact]({SITE}/contact/): coordonnées, zone d'intervention et déroulé d'une demande de chiffrage.", "",
        "## Marques représentées", ""]
    for b in brands:
        n = len([x for x in products if x["brand"] == b["id"]])
        cats = b["cats"].rstrip(".")
        cats = cats[:1].lower() + cats[1:]
        lines.append(f"- [{b['name']}]({SITE}/marques/{SLUG[b['id']]}/): {b['tagline']}. {n} pièce{'s' if n > 1 else ''} : {cats}.")
    lines += ["", "## Informations légales", "",
        f"- [Mentions légales et données personnelles]({SITE}/mentions-legales/): éditeur, hébergeur, traitement des données personnelles, droits RGPD, cookies et services tiers.", "",
        "## Faits clés", "",
        "- Éditeur : Scanideal SARL, SIREN 489 193 987, RCS Melun.",
        "- Adresse : 100 rue Grande, 77430 Champagne-sur-Seine, France.",
        "- Contact : info@scanideal.com, téléphone 06 76 77 55 33.",
        "- Zone d'intervention : France entière.",
        "- Clientèle : revendeurs (showrooms), architectes d'intérieur, collectivités et entreprises (éducation, bureaux, lieux publics).",
        "- Statut : agent commercial des fabricants ; les demandes de chiffrage et d'échantillons se font par la page Contact.", ""]
    return "\n".join(lines)

def prod_url(p): return f"/marques/{SLUG[p['brand']]}/{p['id']}/"
_SIZES = {}
def img_info(path):
    """(chemin absolu, largeur, hauteur) d'une image locale du dépôt, ou None si absente."""
    if not path or path.startswith("http"): return None
    f = os.path.join(ROOT, path.lstrip("/"))
    if not os.path.exists(f): return None
    if f not in _SIZES:
        from PIL import Image
        _SIZES[f] = Image.open(f).size
    return ("/" + path.lstrip("/"), *_SIZES[f])

def _sent(t):
    t = t.strip()
    return t if t.endswith((".", "!", "?", "…")) else t + "."

def product_page(p):
    import collections
    canon = f"{SITE}{prod_url(p)}"; b = next(x for x in brands if x["id"] == p["brand"]); bname = b["name"]; burl = f"{SITE}/marques/{SLUG[b['id']]}/"
    m = re.match(r"^(.*?),\s*(\d{4})$", p["designer"]); designer, year = (m.group(1), m.group(2)) if m else (p["designer"], None)
    studio = designer.lower() in {bname.lower(), "rye", "cph lighting", "gramrode", "gm design"}
    who = "" if studio else (f"Dessin : {designer}" + (f", {year}" if year else ""))
    main = img_info(p.get("img")); extras = [i for i in (img_info(x) for x in p.get("extra", [])) if i]
    fin = ", ".join(p["finishes"])
    parts = [f"{p['name']} est une pièce de la catégorie « {p['cat']} » de {bname}, représentée en France par Scanideal."]
    if not studio: parts.append(f"Elle est dessinée par {designer}" + (f" ({year})" if year else "") + ".")
    parts += [_sent(p["desc"]), f"Dimensions : {_sent(p['dims'])}", f"Matières : {_sent(p['mat'])}", f"Finitions proposées : {_sent(fin)}", "Les prix et les délais sont communiqués sur demande, depuis la page Contact."]
    brief = " ".join(parts)
    dl = [("Marque", f'<a href="/marques/{SLUG[b["id"]]}/">{e(bname)}</a>'), ("Catégorie", e(p["cat"]))]
    if not studio: dl.append(("Designer", e(designer)))
    if year: dl.append(("Année de création", e(year)))
    dl += [("Dimensions", e(p["dims"])), ("Matières", e(p["mat"])), ("Finitions", e(fin))]
    opts = ""
    if p.get("opts") and (len(p["opts"]) > 1 or p["opts"][0]["values"] != p["finishes"]):
        opts = '<section><h2>Choix possibles</h2><dl class="dl">' + "".join(f'<dt>{e(o["label"])}</dt><dd>{e(", ".join(o["values"]))}</dd>' for o in p["opts"]) + "</dl></section>"
    gal = ""
    if extras:
        gal = '<section><h2>Autres vues</h2><div class="gal">' + "".join(f'<figure><img src="{ea(i[0])}" alt="{ea(p["name"])}, vue {n}" loading="lazy" width="{i[1]}" height="{i[2]}"></figure>' for n, i in enumerate(extras, 1)) + "</div></section>"
    same = [q for q in products if q["brand"] == p["brand"] and q["cat"] == p["cat"] and q["id"] != p["id"]][:8] or [q for q in products if q["brand"] == p["brand"] and q["id"] != p["id"]][:6]
    rel = ""
    if same: rel = f'<section><h2>Autres pièces {"de la catégorie « " + e(p["cat"]) + " » " if any(q["cat"] == p["cat"] for q in same) else ""}chez {e(bname)}</h2><ul class="plist">' + "".join(f'<li><a href="{prod_url(q)}">{e(q["name"])}</a></li>' for q in same) + "</ul></section>"
    img_tag = f'<img src="{ea(main[0])}" alt="{ea(p["name"])}, {ea(bname)}" width="{main[1]}" height="{main[2]}" fetchpriority="high" style="mix-blend-mode:multiply">' if main else ""
    inner = f'''<div class="w"><nav class="bc" aria-label="Fil d'Ariane"><a href="/">Accueil</a> › <a href="/marques/">Les marques</a> › <a href="/marques/{SLUG[b["id"]]}/">{e(bname)}</a> › <span>{e(p["name"])}</span></nav>
<div class="hero"><div><p class="eyebrow">{e(bname)} · {e(p["cat"])}</p><h1>{e(p["name"])}</h1>{f'<p class="lead">{e(who)}</p>' if who else ""}
<p style="margin-top:28px"><a class="btn" href="/contact/">Demander un chiffrage</a> <a class="btn alt" href="/">Voir dans le catalogue interactif</a></p><p style="font-size:14px;color:#6B655C">Prix et délais sur demande.</p></div>{img_tag}</div>
<section><h2>{e(p["name"])} en bref</h2><p style="max-width:820px">{e(brief)}</p></section>
<section><h2>Caractéristiques</h2><dl class="dl">{"".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in dl)}</dl></section>
{opts}{gal}{rel}</div>'''
    t = f"{p['name']} | {bname} | Scanideal"
    if len(t) > 62: t = f"{p['name']} | {bname}"
    if len(t) > 62: t = p["name"][:60]
    d = f"{p['name']}, {p['cat'].lower()} {bname}" + ("" if studio else f", par {designer}") + "."
    for sent in re.split(r"(?<=[a-zà-ÿ0-9)][.!?])\s+", _sent(p["desc"])):
        if sent.startswith(p["name"]) and " par " in sent[:len(p["name"]) + 30]: continue  # répète le nom et le designer déjà cités
        if len(d) + 1 + len(sent) <= 158: d += " " + sent
        else: break
    if len(d) < 110 and len(d) + 40 <= 158: d += " Finitions et chiffrage sur demande."
    d = d[:158].rsplit(" ", 1)[0].rstrip(",;:") + "." if len(d) > 158 else d
    imgs = [SITE + x[0] for x in ([main] if main else []) + extras]
    prod = {"@type": "Product", "@id": canon + "#product", "name": p["name"], "description": _sent(p["desc"]), "url": canon, "category": p["cat"], "material": p["mat"],
            "brand": {"@type": "Brand", "@id": burl + "#brand", "name": bname, "url": burl},
            "additionalProperty": ([{"@type": "PropertyValue", "name": "Designer", "value": designer}] if not studio else []) + [{"@type": "PropertyValue", "name": "Dimensions", "value": p["dims"]}, {"@type": "PropertyValue", "name": "Finitions", "value": fin}]}
    if imgs: prod["image"] = imgs
    jl = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "dateModified": DM, "@id": canon, "url": canon, "name": t, "description": d, "inLanguage": "fr-FR", "isPartOf": {"@id": SITE + "/#website"}, "mainEntity": {"@id": canon + "#product"}, "breadcrumb": {"@id": canon + "#breadcrumb"}},
        prod,
        {"@type": "BreadcrumbList", "@id": canon + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Les marques", "item": SITE + "/marques/"},
            {"@type": "ListItem", "position": 3, "name": bname, "item": burl}, {"@type": "ListItem", "position": 4, "name": p["name"], "item": canon}]}]}
    return page(inner, t, d, canon, SITE + (main[0] if main else "/assets/scanideal-logo.png"), jl)

def not_found_page():
    links = " · ".join(f'<a href="/marques/{SLUG[b["id"]]}/">{e(b["name"])}</a>' for b in brands)
    inner = f'''<div class="w"><section style="padding-top:clamp(48px,7vw,96px)"><p class="eyebrow">Erreur 404</p><h1>Cette page n'existe pas</h1><p class="lead">L'adresse saisie ne correspond à aucune page de Scanideal, ou la page a été déplacée.</p>
<a class="btn" href="/">Retour à l'accueil</a> <a class="btn" style="background:none;color:#1C1B19;border:1px solid #1C1B19" href="/catalogue/">Voir le catalogue</a> <a class="btn" style="background:none;color:#1C1B19;border:1px solid #1C1B19" href="/contact/">Nous contacter</a></section>
<section><h2>Les marques représentées</h2><p style="max-width:820px">{links}</p></section>
<section><h2>Vous cherchiez quelque chose de précis ?</h2><p style="max-width:820px">Écrivez-nous à <a href="mailto:info@scanideal.com">info@scanideal.com</a> ou appelez le <a href="tel:+33676775533">06 76 77 55 33</a> : Scanideal vous répond personnellement.</p></section></div>'''
    return page(inner, "Page introuvable | Scanideal", "Cette page n'existe pas. Retrouvez le catalogue, les marques danoises représentées par Scanideal ou contactez-nous.", None, None, None, robots="noindex, follow")

DM = "@@DATE_MODIFIEE@@"
DATES_FILE = os.path.join(ROOT, "tools", "dates-pages.json")
DATES = json.load(open(DATES_FILE, encoding="utf-8"))
TODAY = os.environ.get("GEN_DATE") or datetime.date.today().isoformat()

def page_date(key, signature):
    """Date de dernière modification d'une page : conservée tant que son contenu (signature) ne change pas."""
    h = hashlib.sha256(signature.encode("utf-8")).hexdigest()
    ent = DATES.setdefault(key, {"date": TODAY, "hash": None})
    if ent["hash"] is None: ent["hash"] = h          # première mesure : on garde la date de départ
    elif ent["hash"] != h: ent["date"], ent["hash"] = TODAY, h
    return ent["date"]

def write(path, content):
    if DM in content:
        key = "/" + os.path.relpath(os.path.dirname(path), ROOT).replace(os.sep, "/") + "/"
        content = content.replace(DM, page_date(key, content))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(content)

for b in brands:
    slug, content = brand_page(b)
    write(f"{ROOT}/marques/{slug}/index.html", content)
write(f"{ROOT}/marques/index.html", index_page())
write(f"{ROOT}/catalogue/index.html", catalogue_page())
write(f"{ROOT}/contact/index.html", contact_page())
write(f"{ROOT}/mentions-legales/index.html", legal_page())
write(f"{ROOT}/llms.txt", llms_txt())
write(f"{ROOT}/404.html", not_found_page())
for _p in products:
    write(f"{ROOT}{prod_url(_p)}index.html", product_page(_p))

# Accueil : date = dernier changement de contenu de l'application (hors bloc pré-rendu, qui en est dérivé).
_src = open(os.path.join(ROOT, "Scanideal v2.dc.html"), encoding="utf-8").read()
page_date("/", re.sub(r"<!-- PRERENDER:START.*?<!-- PRERENDER:END -->", "", _src, flags=re.S))
urls = [SITE + "/", SITE + "/marques/", SITE + "/catalogue/", SITE + "/contact/", SITE + "/mentions-legales/"] + [f"{SITE}/marques/{SLUG[b['id']]}/" for b in brands] + [SITE + prod_url(p) for p in products]
def _lastmod(u): return DATES[u.replace(SITE, "") or "/"]["date"]
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
    f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{_lastmod(u)}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>{'1.0' if u.endswith('.com/') else ('0.6' if u.count('/') > 5 else '0.8')}</priority>\n  </url>\n" for u in urls) + "</urlset>\n"
write(ROOT + "/sitemap.xml", sm)
json.dump(DATES, open(DATES_FILE, "w", encoding="utf-8"), indent=1, ensure_ascii=False); open(DATES_FILE, "a").write("\n")
print("pages:", len(brands) + 4 + len(products), "urls sitemap:", len(urls))
