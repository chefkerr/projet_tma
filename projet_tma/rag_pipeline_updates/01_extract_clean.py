# -*- coding: utf-8 -*-
"""
Étape 1 : Extraction + Nettoyage (Sprint 1, J5-J8, BF6)

- Extraction du texte de chaque PDF (pdfplumber)
- Découpage du texte brut par sections connues (basé sur les titres de section
  utilisés dans le template PDF : Symptômes observés, Description détaillée,
  Diagnostic technique, Cause racine, Étapes de résolution,
  Vérification post-résolution, Actions préventives, Mots-clés)
- Nettoyage : suppression des espaces multiples, lignes vides, artefacts
  d'en-tête/pied de page

Entrée  : source_pdfs/*.pdf
Sortie  : data/incidents_clean.json
"""
import json
import re
from pathlib import Path

import pdfplumber

BASE_DIR = Path(__file__).parent
PDF_DIR = BASE_DIR / "source_pdfs"
OUT_FILE = BASE_DIR / "data" / "incidents_clean.json"

# Titres de section attendus dans les PDF, dans l'ordre où ils apparaissent.
SECTION_HEADERS = [
    "Symptômes observés",
    "Description détaillée",
    "Diagnostic technique",
    "Cause racine",
    "Étapes de résolution",
    "Vérification post-résolution",
    "Actions préventives",
    "Mots-clés",
]

# Lignes récurrentes d'en-tête / pied de page à supprimer (bruit non informatif)
NOISE_PATTERNS = [
    r"^DXC Technology.*TMA-KB-INC-\d+\s*$",
    r"^Document interne.*Page \d+\s*$",
]


def clean_text(raw: str) -> str:
    """Nettoyage : suppression du bruit, des espaces multiples et lignes vides."""
    text = raw
    for pattern in NOISE_PATTERNS:
        text = re.sub(pattern, "", text, flags=re.MULTILINE)
    # Normalisation des espaces
    text = re.sub(r"[ \t]+", " ", text)
    # Suppression des lignes vides multiples
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def extract_pdf_text(pdf_path: Path) -> str:
    """Extraction brute du texte de toutes les pages d'un PDF."""
    full_text = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            full_text.append(page_text)
    return "\n".join(full_text)


def split_sections(clean_full_text: str) -> dict:
    """
    Découpe le texte nettoyé en sections à partir des titres connus.
    Retourne un dict {section_title: section_text}.
    """
    # Construire un pattern qui capture la position de chaque titre de section
    escaped_headers = [re.escape(h) for h in SECTION_HEADERS]
    header_pattern = "(" + "|".join(escaped_headers) + ")"

    matches = list(re.finditer(header_pattern, clean_full_text))
    sections = {}
    for i, m in enumerate(matches):
        title = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(clean_full_text)
        section_text = clean_full_text[start:end].strip(" \n:")
        sections[title] = section_text
    return sections


def parse_header_metadata(clean_full_text: str, filename: str) -> dict:
    """Extrait l'identifiant, le label et les métadonnées de bandeau (type, priorité...)."""
    meta = {"source_file": filename}

    m_id = re.search(r"Identifiant\s*:\s*(INC-\d+)", clean_full_text)
    meta["incident_id"] = m_id.group(1) if m_id else None

    m_cat = re.search(r"Catégorie\s*:\s*([^/\n]+)/\s*([^\n]+)", clean_full_text)
    if m_cat:
        meta["categorie"] = m_cat.group(1).strip()
        meta["sous_categorie"] = m_cat.group(2).strip()

    m_type = re.search(r"TYPE\s+PRIORITÉ.*?\n?\s*([A-Za-zÀ-ÿ]+)\s+(P[1-4])\s*--\s*([A-Za-zÀ-ÿ]+)\s+([A-Za-zÀ-ÿ]+)\s+([A-Za-zÀ-ÿé]+)",
                          clean_full_text)
    if m_type:
        meta["type"] = m_type.group(1)
        meta["priorite"] = m_type.group(2)
        meta["criticite"] = m_type.group(3)
        meta["impact"] = m_type.group(4)
        meta["urgence"] = m_type.group(5)

    m_env = re.search(r"ENVIRONNEMENT\s+TEMPS DE RÉSOLUTION ESTIMÉ\s*\n?\s*([A-Za-zÀ-ÿ() ]+?)\s{2,}",
                       clean_full_text)
    if m_env:
        meta["environnement"] = m_env.group(1).strip()

    m_kw = re.search(r"Mots-clés\s*:\s*(.+)", clean_full_text)
    if m_kw:
        raw_kw = m_kw.group(1)
        meta["mots_cles"] = [k.strip() for k in re.split(r"·|,", raw_kw) if k.strip()]

    # Label = titre complet, potentiellement réparti sur plusieurs lignes,
    # situé avant la ligne "Identifiant : ..."
    before_id = clean_full_text.split("Identifiant")[0]
    label_lines = [l.strip() for l in before_id.split("\n") if l.strip()]
    if label_lines:
        meta["label"] = " ".join(label_lines)

    return meta


def main():
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results = []

    pdf_files = sorted(PDF_DIR.glob("*.pdf"))
    print(f"{len(pdf_files)} fichiers PDF trouvés dans {PDF_DIR}")

    for pdf_path in pdf_files:
        raw_text = extract_pdf_text(pdf_path)
        cleaned = clean_text(raw_text)
        sections = split_sections(cleaned)
        metadata = parse_header_metadata(cleaned, pdf_path.name)

        record = {**metadata, "sections": sections}
        results.append(record)
        print(f"  Extrait : {metadata.get('incident_id', '?')} - {metadata.get('label', pdf_path.name)[:60]}")

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n{len(results)} incidents extraits et nettoyés -> {OUT_FILE}")


if __name__ == "__main__":
    main()
