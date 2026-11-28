import { useState, useEffect } from "react";
import { api, ApiError } from "../api/client";

function KpiCard({ label, value, suffix = "", tone = "default" }) {
  return (
    <div className={`kpi-card kpi-${tone}`}>
      <div className="kpi-value">{value ?? "--"}{value != null ? suffix : ""}</div>
      <div className="kpi-label">{label}</div>
    </div>
  );
}

export default function MonitoringPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [erreur, setErreur] = useState(null);

  useEffect(() => {
    api
      .adminStats()
      .then(setStats)
      .catch((e) => setErreur(e instanceof ApiError ? e.message : "Erreur de chargement des statistiques."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <>
        <header className="page-header"><h1>Tableau de bord</h1></header>
        <div className="empty-state">Chargement des statistiques...</div>
      </>
    );
  }

  if (erreur) {
    return (
      <>
        <header className="page-header"><h1>Tableau de bord</h1></header>
        <div className="page-body"><div className="error-banner">{erreur}</div></div>
      </>
    );
  }

  const { monitoring, comparaison_modeles, ingenieurs_actifs, nb_chunks_indexes } = stats;
  const tempsMax = Math.max(1, ...comparaison_modeles.map((m) => m.temps_moyen_secondes || 0));
  const messagesMax = Math.max(1, ...comparaison_modeles.map((m) => m.nb_messages || 0));

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Tableau de bord</h1>
          <div className="subtitle">Statistiques d'usage du système et comparaison des modèles LLM.</div>
        </div>
      </header>

      <div className="page-body">
        <div className="kpi-grid">
          <KpiCard label="Chunks indexés (ChromaDB)" value={nb_chunks_indexes} />
          <KpiCard label="Messages générés" value={monitoring.nb_messages_total} />
          <KpiCard
            label="Taux de succès global"
            value={monitoring.taux_succes_global}
            suffix="%"
            tone={monitoring.taux_succes_global >= 70 ? "success" : "warning"}
          />
          <KpiCard label="Temps de réponse moyen" value={monitoring.temps_reponse_moyen_secondes} suffix=" s" />
          <KpiCard label="Ingénieurs actifs" value={ingenieurs_actifs.nombre} />
        </div>

        <p className="kpi-note">{monitoring.taux_succes_note}</p>

        <h2 className="section-title">Comparaison des modèles LLM</h2>
        <div className="card model-comparison-card">
          <table className="stats-table">
            <thead>
              <tr>
                <th>Modèle</th>
                <th>Messages</th>
                <th>Temps moyen</th>
                <th>Taux de succès</th>
              </tr>
            </thead>
            <tbody>
              {comparaison_modeles.map((m) => (
                <tr key={m.modele}>
                  <td className="stats-model-name">{m.modele}</td>
                  <td>
                    <div className="bar-cell">
                      <div className="bar-track">
                        <div className="bar-fill bar-purple" style={{ width: `${(m.nb_messages / messagesMax) * 100}%` }} />
                      </div>
                      <span>{m.nb_messages}</span>
                    </div>
                  </td>
                  <td>
                    <div className="bar-cell">
                      <div className="bar-track">
                        <div className="bar-fill bar-green" style={{ width: `${(m.temps_moyen_secondes / tempsMax) * 100}%` }} />
                      </div>
                      <span>{m.temps_moyen_secondes} s</span>
                    </div>
                  </td>
                  <td>
                    <span className={`pill ${m.taux_succes >= 70 ? "statut-valide" : "statut-en_attente"}`}>
                      {m.taux_succes}%
                    </span>
                  </td>
                </tr>
              ))}
              {comparaison_modeles.length === 0 && (
                <tr><td colSpan={4} className="empty-state">Aucune donnée pour le moment.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <h2 className="section-title">Historique des temps de réponse</h2>
        <div className="card model-comparison-card">
          <table className="stats-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Messages</th>
                <th>Temps moyen</th>
              </tr>
            </thead>
            <tbody>
              {monitoring.serie_temporelle.map((s) => (
                <tr key={s.date}>
                  <td>{new Date(s.date).toLocaleDateString("fr-FR")}</td>
                  <td>{s.nb_messages}</td>
                  <td>{s.temps_moyen_secondes} s</td>
                </tr>
              ))}
              {monitoring.serie_temporelle.length === 0 && (
                <tr><td colSpan={3} className="empty-state">Aucune donnée pour le moment.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <h2 className="section-title">Ingénieurs actifs</h2>
        <div className="card model-comparison-card">
          <table className="stats-table">
            <thead>
              <tr>
                <th>Ingénieur</th>
                <th>Conversations démarrées</th>
              </tr>
            </thead>
            <tbody>
              {ingenieurs_actifs.details.map((i) => (
                <tr key={i.username}>
                  <td>{i.username}</td>
                  <td>{i.nb_conversations}</td>
                </tr>
              ))}
              {ingenieurs_actifs.details.length === 0 && (
                <tr><td colSpan={2} className="empty-state">Aucun ingénieur actif pour le moment.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
