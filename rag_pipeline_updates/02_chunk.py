# -*- coding: utf-8 -*-
"""
Étape 2 : Chunking sémantique (Sprint 1, J9-J10)

Stratégie retenue : 1 chunk = 1 groupe de sections sémantiquement liées,
plutôt qu'1 chunk par section isolée (trop petit, perd le contexte) ou
1 chunk par document entier (trop gros, dilue la pertinence).

Chaque incident produit exactement 3 chunks :
  - "probleme"   : Symptômes observés + Description détaillée
  - "diagnostic" : Diagnostic technique + Cause racine
  - "resolution" : Étapes de résolution + Vérification post-résolution
                    + Actions préventives

Chaque chunk est préfixé d'un en-tête de contexte (id, label, type,
priorité, catégorie, mots-clés) afin de rester compréhensible même
lorsqu'il est retrouvé isolément par la recherche sémantique.

Entrée  : data/incidents_clean.json
Sortie  : data/chunks.json
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent
IN_FILE = BASE_DIR / "data" / "incidents_clean.json"
OUT_FILE = BASE_DIR / "data" / "chunks.json"

CHUNK_GROUPS = {
    "probleme": ["Symptômes observés", "Description détaillée"],
    "diagnostic": ["Diagnostic technique", "Cause racine"],
    "resolution": ["Étapes de résolution", "Vérification post-résolution", "Actions préventives"],
}

CHUNK_TITLES = {
    "probleme": "Problème rencontré",
    "diagnostic": "Diagnostic et cause racine",
    "resolution": "Résolution et prévention",
}


def build_header(incident: dict) -> str:
    mots_cles = ", ".join(incident.get("mots_cles", []))
    return (
        f"Incident {incident['incident_id']} -- {incident['label']}\n"
        f"Catégorie : {incident.get('categorie', '')} / {incident.get('sous_categorie', '')} | "
        f"Type : {incident.get('type', '')} | "
        f"Priorité : {incident.get('priorite', '')} ({incident.get('criticite', '')})\n"
        f"Mots-clés : {mots_cles}\n"
    )


def build_chunks_for_incident(incident: dict) -> list:
    header = build_header(incident)
    sections = incident.get("sections", {})
    chunks = []

    for chunk_type, section_names in CHUNK_GROUPS.items():
        parts = []
        for name in section_names:
            content = sections.get(name)
            if content:
                parts.append(f"{name} :\n{content}")
        if not parts:
            continue

        chunk_text = header + "\n" + f"[{CHUNK_TITLES[chunk_type]}]\n" + "\n\n".join(parts)

        chunk_id = f"{incident['incident_id']}_{chunk_type}"
        chunks.append({
            "chunk_id": chunk_id,
            "text": chunk_text,
            "metadata": {
                "incident_id": incident["incident_id"],
                "label": incident["label"],
                "chunk_type": chunk_type,
                "categorie": incident.get("categorie", ""),
                "sous_categorie": incident.get("sous_categorie", ""),
                "type": incident.get("type", ""),
                "priorite": incident.get("priorite", ""),
                "criticite": incident.get("criticite", ""),
                "source_file": incident.get("source_file", ""),
            },
        })

    return chunks


def main():
    with open(IN_FILE, "r", encoding="utf-8") as f:
        incidents = json.load(f)

    all_chunks = []
    for incident in incidents:
        chunks = build_chunks_for_incident(incident)
        all_chunks.extend(chunks)
        print(f"  {incident['incident_id']} -> {len(chunks)} chunks")

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    print(f"\n{len(incidents)} incidents -> {len(all_chunks)} chunks au total -> {OUT_FILE}")
    avg_len = sum(len(c["text"]) for c in all_chunks) / len(all_chunks)
    print(f"Longueur moyenne d'un chunk : {avg_len:.0f} caractères")


if __name__ == "__main__":
    main()
