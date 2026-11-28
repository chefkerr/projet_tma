import { useState } from "react";
import { api, ApiError } from "../api/client";

const CATEGORIES = ["Applicatif", "Infrastructure", "Base de données"];
const CRITICITES = ["Faible", "Moyenne", "Élevée", "Critique"];

const CHAMPS_INITIAUX = {
  label: "",
  categorie: "Applicatif",
  sous_categorie: "",
  type_incident: "Incident",
  criticite: "Moyenne",
  impact: "Moyen",
  urgence: "Moyenne",
  environnement: "Production",
  symptomes: "",
  description: "",
  diagnostic: "",
  cause_racine: "",
  etapes_resolution: "",
  verification: "",
  actions_preventives: "",
  mots_cles: "",
};

function Field({ label, hint, children }) {
  return (
    <label className="form-field">
      <span className="form-label">{label}</span>
      {hint && <span className="form-hint">{hint}</span>}
      {children}
    </label>
  );
}

export default function NewIncidentPage() {
  const [form, setForm] = useState(CHAMPS_INITIAUX);
  const [submitting, setSubmitting] = useState(false);
  const [erreur, setErreur] = useState(null);
  const [succes, setSucces] = useState(null);

  const update = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setErreur(null);
    setSucces(null);
    try {
      const result = await api.createIncident(form);
      setSucces(result);
      setForm(CHAMPS_INITIAUX);
    } catch (e) {
      setErreur(e instanceof ApiError ? e.message : "Erreur réseau lors de la soumission.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Soumettre un nouvel incident</h1>
          <div className="subtitle">
            Ce cas sera ajouté à la base de connaissances après validation par un administrateur.
          </div>
        </div>
      </header>

      <div className="page-body">
        {erreur && <div className="error-banner">{erreur}</div>}
        {succes && (
          <div className="success-banner">
            Incident <strong>{succes.incident_id}</strong> soumis avec succès -- en attente de validation.
          </div>
        )}

        <form className="incident-form card" onSubmit={handleSubmit}>
          <div className="form-grid">
            <Field label="Titre de l'incident">
              <input required value={form.label} onChange={update("label")}
                     placeholder="Ex. Erreur de quota API tierce dépassé" />
            </Field>

            <Field label="Catégorie">
              <select value={form.categorie} onChange={update("categorie")}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </Field>

            <Field label="Sous-catégorie">
              <input value={form.sous_categorie} onChange={update("sous_categorie")}
                     placeholder="Ex. Intégration API" />
            </Field>

            <Field label="Criticité">
              <select value={form.criticite} onChange={update("criticite")}>
                {CRITICITES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </Field>

            <Field label="Environnement">
              <input value={form.environnement} onChange={update("environnement")} />
            </Field>

            <Field label="Mots-clés" hint="séparés par des virgules">
              <input value={form.mots_cles} onChange={update("mots_cles")}
                     placeholder="api, quota, integration" />
            </Field>
          </div>

          <Field label="Symptômes observés" hint="un symptôme par ligne">
            <textarea rows={2} required value={form.symptomes} onChange={update("symptomes")} />
          </Field>

          <Field label="Description détaillée">
            <textarea rows={3} required value={form.description} onChange={update("description")} />
          </Field>

          <Field label="Étapes de diagnostic technique" hint="une étape par ligne">
            <textarea rows={3} required value={form.diagnostic} onChange={update("diagnostic")} />
          </Field>

          <Field label="Cause racine">
            <textarea rows={2} required value={form.cause_racine} onChange={update("cause_racine")} />
          </Field>

          <Field label="Étapes de résolution" hint="une étape par ligne">
            <textarea rows={3} required value={form.etapes_resolution} onChange={update("etapes_resolution")} />
          </Field>

          <Field label="Vérification post-résolution" hint="une vérification par ligne">
            <textarea rows={2} value={form.verification} onChange={update("verification")} />
          </Field>

          <Field label="Actions préventives" hint="une action par ligne">
            <textarea rows={2} value={form.actions_preventives} onChange={update("actions_preventives")} />
          </Field>

          <button className="btn btn-primary" type="submit" disabled={submitting}>
            {submitting ? "Envoi..." : "Soumettre pour validation"}
          </button>
        </form>
      </div>
    </>
  );
}
