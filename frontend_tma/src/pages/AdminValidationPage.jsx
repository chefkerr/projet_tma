import { useState, useEffect, useCallback } from "react";
import { api, ApiError } from "../api/client";

const ONGLET_STATUTS = [
  { value: "en_attente", label: "En attente" },
  { value: "valide", label: "Validés" },
  { value: "rejete", label: "Rejetés" },
];

export default function AdminValidationPage() {
  const [statut, setStatut] = useState("en_attente");
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState(null);
  const [actionMsg, setActionMsg] = useState(null);
  const [busyId, setBusyId] = useState(null);

  const charger = useCallback(() => {
    setLoading(true);
    api.listIncidents(statut).then(setIncidents).finally(() => setLoading(false));
  }, [statut]);

  useEffect(() => {
    charger();
  }, [charger]);

  const handleValider = async (incident) => {
    setBusyId(incident.id);
    setActionMsg(null);
    try {
      const result = await api.validerIncident(incident.id, "admin");
      setActionMsg({ type: "success", text: `${result.incident_id} indexé (${result.nb_chunks_ajoutes} chunks ajoutés).` });
      charger();
    } catch (e) {
      setActionMsg({ type: "error", text: e instanceof ApiError ? e.message : "Échec de la validation." });
    } finally {
      setBusyId(null);
    }
  };

  const handleRejeter = async (incident) => {
    const reason = window.prompt(`Raison du rejet de ${incident.incident_id} ?`, "");
    if (reason === null) return;
    setBusyId(incident.id);
    setActionMsg(null);
    try {
      await api.rejeterIncident(incident.id, reason);
      setActionMsg({ type: "success", text: `${incident.incident_id} rejeté.` });
      charger();
    } catch (e) {
      setActionMsg({ type: "error", text: e instanceof ApiError ? e.message : "Échec du rejet." });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Validation des incidents soumis</h1>
          <div className="subtitle">Contrôle avant renforcement de la base de connaissances (BF6).</div>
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

        {actionMsg && (
          <div className={actionMsg.type === "success" ? "success-banner" : "error-banner"}>
            {actionMsg.text}
          </div>
        )}

        {loading && <div className="empty-state">Chargement...</div>}

        {!loading && incidents.length === 0 && (
          <div className="empty-state">Aucun incident dans cette catégorie.</div>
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
                  <p><strong>Description :</strong> {inc.description}</p>
                  <p><strong>Cause racine :</strong> {inc.cause_racine}</p>
                  <p><strong>Étapes de résolution :</strong></p>
                  <pre>{inc.etapes_resolution}</pre>

                  {inc.status === "en_attente" && (
                    <div className="review-actions">
                      <button className="btn btn-success" disabled={busyId === inc.id} onClick={() => handleValider(inc)}>
                        {busyId === inc.id ? "..." : "Valider et indexer"}
                      </button>
                      <button className="btn btn-danger" disabled={busyId === inc.id} onClick={() => handleRejeter(inc)}>
                        Rejeter
                      </button>
                    </div>
                  )}
                  {inc.status === "rejete" && inc.rejection_reason && (
                    <p className="rejection-reason"><strong>Motif du rejet :</strong> {inc.rejection_reason}</p>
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
