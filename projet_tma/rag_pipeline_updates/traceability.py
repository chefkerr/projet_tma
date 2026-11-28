# -*- coding: utf-8 -*-
"""
Module BF8 : Traçabilité

Enregistre chaque analyse effectuée dans PostgreSQL (table historique_analyses) :
date, requête de l'ingénieur, documents retrouvés, diagnostic généré,
modèle IA utilisé, temps de traitement.

Remplace historique.sqlite3 (fichier local perdu sur Vercel).
Même interface qu'avant : init_db(), log_analysis(), get_history().
"""
import json
from datetime import datetime

from vector_store import _connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS historique_analyses (
    id SERIAL PRIMARY KEY,
    date_analyse TEXT NOT NULL,
    requete_ingenieur TEXT NOT NULL,
    documents_utilises TEXT NOT NULL,   -- JSON : liste des incident_id + scores
    diagnostic_genere TEXT NOT NULL,
    modele_ia TEXT NOT NULL,
    temps_traitement_secondes REAL NOT NULL
);
"""


def init_db():
    with _connect() as conn:
        conn.execute(SCHEMA)


def log_analysis(requete: str, retrieved_chunks: list, diagnostic_result: dict):
    """Enregistre une analyse complète dans l'historique."""
    init_db()
    documents_utilises = [
        {"incident_id": c["metadata"]["incident_id"], "similarity": c["similarity"]}
        for c in retrieved_chunks
    ]
    with _connect() as conn:
        conn.execute(
            """INSERT INTO historique_analyses
               (date_analyse, requete_ingenieur, documents_utilises, diagnostic_genere,
                modele_ia, temps_traitement_secondes)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                datetime.now().isoformat(timespec="seconds"),
                requete,
                json.dumps(documents_utilises, ensure_ascii=False),
                diagnostic_result["diagnostic"],
                diagnostic_result["modele"],
                diagnostic_result["temps_traitement"],
            ),
        )


def get_history(limit: int = 20) -> list:
    """Récupère les dernières analyses enregistrées."""
    init_db()
    with _connect() as conn:
        cur = conn.execute(
            "SELECT * FROM historique_analyses ORDER BY id DESC LIMIT %s", (limit,)
        )
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


if __name__ == "__main__":
    init_db()
    print("Table de traçabilité initialisée dans PostgreSQL.")
    print(f"{len(get_history())} analyse(s) enregistrée(s) jusqu'à présent.")
