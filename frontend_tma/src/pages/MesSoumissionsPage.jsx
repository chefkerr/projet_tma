import { useState, useEffect, useCallback } from "react";
import { api } from "../api/client";

const ONGLET_STATUTS = [
  { value: "all", label: "Toutes" },
  { value: "en_attente", label: "En attente" },
  { value: "valide", label: "Validées" },
  { value: "rejete", label: "Rejetées" },
];

export default function MesSoumissionsPage() {
  const [statut, setStatut] = useState("all");
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState(null);

  const charger = useCallback(() => {
    setLoading(true);
    api.mesIncidents(statut).then(setIncidents).finally(() => setLoading(false));
  }, [statut]);

  useEffect(() => {
    charger();
  }, [charger]);

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Mes soumissions</h1>
          <div className="subtitle">Suivi des incidents que vous avez soumis via le formulaire de renforcement.</div>
        </div>
      </header>

      <div className="page-body">
        <div className="tabs">
          {ONGLET_STATUTS.map((o) => (
            <button
              key={o.value}
              className={`tab ${statut === o.value ? "active" : ""}`}
              onClick={() => setStatut(o.value)}
            >
              {o.label}
            </button>
          ))}
        </div>

        {loading && <div className="empty-state">Chargement...</div>}

        {!loading && incidents.length === 0 && (
          <div className="empty-state">
            Aucune soumission dans cette catégorie.<br />
            Vous pouvez en soumettre une depuis la page « Soumettre un incident ».
          </div>
        )}

        <div className="incident-review-list">
          {incidents.map((inc) => (
            <div className="card incident-review-card" key={inc.id}>
              <div className="incident-review-header" onClick={() => setExpandedId(expandedId === inc.id ? null : inc.id)}>
                <div>
                  <span className={`pill statut-${inc.status}`}>{inc.status.replace("_", " ")}</span>
                  <span className="incident-review-id">{inc.incident_id}</span>
                  <span className="incident-review-label">{inc.label}</span>
                </div>
                <span className="incident-review-cat">{inc.categorie}</span>
              </div>

              {expandedId === inc.id && (
                <div className="incident-review-body">
                  <p><strong>Soumis le :</strong> {new Date(inc.submitted_at).toLocaleString("fr-FR")}</p>
                  <p><strong>Description :</strong> {inc.description}</p>
                  <p><strong>Cause racine :</strong> {inc.cause_racine}</p>
                  <p><strong>Étapes de résolution :</strong></p>
                  <pre>{inc.etapes_resolution}</pre>

                  {inc.status === "valide" && (
                    <p className="statut-info-valide">
                      ✓ Validé le {new Date(inc.validated_at).toLocaleString("fr-FR")} par {inc.validated_by} --
                      intégré à la base de connaissances.
                    </p>
                  )}
                  {inc.status === "rejete" && (
                    <p className="rejection-reason">
                      <strong>Motif du rejet :</strong> {inc.rejection_reason || "(aucun motif précisé)"}
                    </p>
                  )}
                  {inc.status === "en_attente" && (
                    <p className="statut-info-attente">En attente d'examen par un administrateur.</p>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
