#!/usr/bin/env python3
"""Génère le rapport d'audit SEO / GEO / AEO (Word + PDF) à partir d'un fichier JSON.

Usage : python3 tools/audit_report.py audits-seo/donnees.json
Sortie : audits-seo/seo-audit-<domaine>-<date>.docx et .pdf (PDF via LibreOffice, s'il est installé).
Dépendance : pip install python-docx

Format du JSON (voir .claude/skills/seo-geo-aeo/SKILL.md, étape 5) :
{
  "domain": "scanideal.com", "date": "2026-12-04", "audit_type": "AUDIT COMPLET",
  "scores": {"SEO": {"score": 8, "status": "Solide", "takeaway": "..."}, "GEO": {...}, "AEO": {...}},
  "summary": "Paragraphe de synthèse (3 à 5 phrases).",
  "pages": [["URL", "Type", "Notes"], ...],
  "sections": {"SEO": [{"title": "SEO technique", "rows": [["Signal", "Constat", "Bon|À améliorer|Manquant|Critique"], ...]}], "GEO": [...], "AEO": [...]},
  "recommendations": [["Critique|Élevée|Moyenne|Gain rapide", "Problème", "Dimension", "Effort", "Impact"], ...],
  "strengths": ["...", "..."]
}"""
import json, os, subprocess, sys
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

NAVY, BLUE, GREEN, AMBER, RED, ORANGE = '1B2A4A', '2563EB', '16A34A', 'D97706', 'DC2626', 'EA580C'
STATUS = {'Bon': GREEN, 'Good': GREEN, 'À améliorer': AMBER, 'Needs Attention': AMBER, 'Manquant': RED, 'Missing': RED, 'Critique': RED}
PRIO = {'Critique': RED, 'Élevée': ORANGE, 'Moyenne': AMBER, 'Gain rapide': GREEN}
LABEL = {'SEO': 'Analyse SEO', 'GEO': 'Analyse GEO', 'AEO': 'Analyse AEO'}
ATTRIBUTION = 'Claude Skill and Plugin by Alex Labat'  # imposée par le skill d'origine


def score_color(n): return GREEN if n >= 8 else AMBER if n >= 5 else RED


def shade(cell, color):
    p = cell._tc.get_or_add_tcPr(); e = OxmlElement('w:shd')
    e.set(qn('w:val'), 'clear'); e.set(qn('w:fill'), color); p.append(e)


def put(cell, text, bold=False, white=False, size=10, center=False):
    cell.text = ''; p = cell.paragraphs[0]; r = p.add_run(str(text)); r.bold = bold; r.font.size = Pt(size)
    if white: r.font.color.rgb = RGBColor(255, 255, 255)
    if center: p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def table(doc, head, rows, widths, color_col=None, colors=None):
    t = doc.add_table(rows=1, cols=len(head)); t.style = 'Table Grid'
    for i, h in enumerate(head): put(t.rows[0].cells[i], h, True, True); shade(t.rows[0].cells[i], NAVY)
    for k, row in enumerate(rows):
        cs = t.add_row().cells
        for i, v in enumerate(row):
            put(cs[i], v)
            if k % 2: shade(cs[i], 'F8F9FA')
        if color_col is not None and colors:
            col = colors.get(row[color_col])
            if col: shade(cs[color_col], col); put(cs[color_col], row[color_col], True, True)
    for row in t.rows:
        for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph()


def box(doc, text, color='EFF6FF'):
    t = doc.add_table(rows=1, cols=1); t.style = 'Table Grid'; shade(t.rows[0].cells[0], color)
    put(t.rows[0].cells[0], text, size=11); doc.add_paragraph()


def build(d, out_docx):
    doc = Document(); s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    for m in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'): setattr(s, m, Inches(1))
    doc.styles['Normal'].font.name = 'Arial'; doc.styles['Normal'].font.size = Pt(11)
    for n, sz in (('Heading 1', 22), ('Heading 2', 15)):
        h = doc.styles[n]; h.font.name = 'Arial'; h.font.size = Pt(sz); h.font.bold = True; h.font.color.rgb = RGBColor.from_string(NAVY)
    # couverture
    for _ in range(5): doc.add_paragraph()
    for txt, sz, col, bold in ((d['domain'], 36, NAVY, True), ("Rapport d'audit SEO / GEO / AEO", 18, BLUE, False), (d.get('audit_type', 'AUDIT COMPLET'), 11, None, True)):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = p.add_run(txt); r.bold = bold; r.font.size = Pt(sz)
        if col: r.font.color.rgb = RGBColor.from_string(col)
    doc.add_paragraph()
    t = doc.add_table(rows=1, cols=3)
    for i, k in enumerate(('SEO', 'GEO', 'AEO')):
        sc = d['scores'][k]; c = t.rows[0].cells[i]; shade(c, score_color(sc['score'])); c.text = ''
        for txt, sz, b in ((k, 10, True), (f"{sc['score']}/10", 30, True), (sc.get('status', ''), 9, False)):
            pp = c.add_paragraph(); pp.alignment = WD_ALIGN_PARAGRAPH.CENTER; rr = pp.add_run(txt); rr.bold = b; rr.font.size = Pt(sz); rr.font.color.rgb = RGBColor(255, 255, 255)
    doc.add_paragraph()
    p = doc.add_paragraph(f"Date de l'audit : {d['date']}"); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()
    # synthèse
    doc.add_heading('Résumé', 1); box(doc, d['summary'])
    rows = [[k, f"{d['scores'][k]['score']}/10", d['scores'][k].get('status', ''), d['scores'][k].get('takeaway', '')] for k in ('SEO', 'GEO', 'AEO')]
    rows.append(['Total', f"{sum(d['scores'][k]['score'] for k in ('SEO', 'GEO', 'AEO'))}/30", '', ''])
    table(doc, ['Dimension', 'Score', 'Statut', 'À retenir'], rows, [1.0, 0.8, 1.2, 3.5])
    if d.get('pages'):
        doc.add_heading('Pages auditées', 1); table(doc, ['URL', 'Type', 'Notes'], d['pages'], [2.4, 1.2, 2.9])
    for k in ('SEO', 'GEO', 'AEO'):
        doc.add_heading(f"{LABEL[k]} ({d['scores'][k]['score']}/10)", 1)
        for sec in d.get('sections', {}).get(k, []):
            doc.add_heading(sec['title'], 2); table(doc, ['Signal', 'Constat', 'Statut'], sec['rows'], [1.5, 3.7, 1.3], 2, STATUS)
    if d.get('recommendations'):
        doc.add_heading('Recommandations prioritaires', 1)
        table(doc, ['Priorité', 'Problème', 'Dimension', 'Effort', 'Impact'], d['recommendations'], [0.9, 2.9, 0.9, 0.8, 1.0], 0, PRIO)
    if d.get('strengths'):
        doc.add_heading('Points forts', 1); box(doc, '\n'.join('- ' + x for x in d['strengths']), 'F0FDF4')
    doc.add_heading('Glossaire', 1)
    for a, b in (('SEO', 'Optimisation pour les moteurs de recherche classiques (Google, Bing).'), ('GEO', 'Optimisation pour les moteurs génératifs (ChatGPT Search, Perplexity, Gemini) qui citent des sources.'), ('AEO', 'Optimisation pour les réponses directes : extraits optimisés, « Autres questions posées », assistants vocaux.')):
        p = doc.add_paragraph(); r = p.add_run(a + ' : '); r.bold = True; p.add_run(b)
    doc.add_paragraph().add_run(ATTRIBUTION).font.size = Pt(9)
    doc.save(out_docx)


def main():
    if len(sys.argv) != 2: sys.exit(__doc__)
    path = sys.argv[1]; d = json.load(open(path, encoding='utf-8'))
    outdir = os.path.dirname(os.path.abspath(path)); base = f"seo-audit-{d['domain'].replace('.', '-')}-{d['date']}"
    docx = os.path.join(outdir, base + '.docx'); build(d, docx); print('Word :', docx)
    try:
        subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', docx, '--outdir', outdir], check=True, capture_output=True, timeout=180)
        print('PDF  :', os.path.join(outdir, base + '.pdf'))
    except (FileNotFoundError, subprocess.SubprocessError) as e:
        print('PDF non généré (LibreOffice « soffice » absent ou en erreur) :', e)


if __name__ == '__main__':
    main()
