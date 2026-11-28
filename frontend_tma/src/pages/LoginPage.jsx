import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../api/client";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [erreur, setErreur] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErreur(null);
    setSubmitting(true);
    try {
      await login(username, password);
      navigate("/");
    } catch (e) {
      setErreur(e instanceof ApiError ? e.message : "Erreur de connexion au serveur.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-shell">
      <div className="login-canvas">
        <div className="login-photo-panel">
          <div className="login-tagline">
            <div className="login-tagline-eyebrow">ÉCOLE MAROCAINE DES SCIENCES DE L'INGÉNIEUR</div>
            <h1 className="login-tagline-title">Assistant intelligent<br />de diagnostic TMA</h1>
            <p className="login-tagline-sub">
              Recherche sémantique, diagnostic automatisé et traçabilité pour les
              équipes de Tierce Maintenance Applicative.
            </p>
          </div>
        </div>

        <form className="login-form-panel" onSubmit={handleSubmit}>
          <img src="/images/ajax-document-loader.png" alt="EMSI" className="login-logo" />
          <div className="login-title">Connexion -- Assistant TMA</div>
          <div className="login-subtitle">Accédez à votre espace</div>

          {erreur && <div className="error-banner">{erreur}</div>}

          <label className="form-field">
            <span className="form-label">Identifiant</span>
            <input
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="ex. jdupont"
            />
          </label>

          <label className="form-field">
            <span className="form-label">Mot de passe</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          <button className="btn btn-primary" type="submit" disabled={submitting || !username || !password}>
            {submitting ? "Connexion..." : "Se connecter"}
          </button>
        </form>
      </div>
    </div>
  );
}