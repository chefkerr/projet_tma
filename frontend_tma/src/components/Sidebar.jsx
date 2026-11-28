import { NavLink, useNavigate, useParams } from "react-router-dom";
import { useEffect, useState, useCallback } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";

function timeAgo(isoString) {
  const diffMs = Date.now() - new Date(isoString).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "à l'instant";
  if (mins < 60) return `il y a ${mins} min`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `il y a ${hours} h`;
  return `il y a ${Math.floor(hours / 24)} j`;
}

export default function Sidebar({ refreshKey }) {
  const [conversations, setConversations] = useState([]);
  const navigate = useNavigate();
  const { id: activeId } = useParams();
  const { user, isAdmin, logout } = useAuth();

  const loadConversations = useCallback(() => {
    api.listConversations().then(setConversations).catch(() => {});
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations, refreshKey]);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-mark">TMA</div>
        <div>
          <div className="brand-name">Assistant TMA</div>
          <div className="brand-org">ÉCOLE MAROCAINE DES SCIENCES DE L'INGÉNIEUR
          </div>
        </div>
      </div>

      <nav className="sidebar-nav">
        <NavLink to="/" end className="nav-item">
          <span>Nouvelle conversation</span>
        </NavLink>
        <NavLink to="/incidents/nouveau" className="nav-item">
          <span>Soumettre un incident</span>
        </NavLink>
        <NavLink to="/incidents/mes-soumissions" className="nav-item">
          <span>Mes soumissions</span>
        </NavLink>
        {isAdmin && (
          <NavLink to="/admin/validation" className="nav-item">
            <span>Validation admin</span>
          </NavLink>
        )}
        {isAdmin && (
          <NavLink to="/admin/monitoring" className="nav-item">
            <span>Tableau de bord</span>
          </NavLink>
        )}
      </nav>

      <div className="sidebar-section-label">Conversations récentes</div>
      <div className="conversation-list">
        {conversations.length === 0 && (
          <div className="conversation-empty">Aucune conversation pour le moment</div>
        )}
        {conversations.map((c) => (
          <button
            key={c.id}
            className={`conversation-item ${String(c.id) === activeId ? "active" : ""}`}
            onClick={() => navigate(`/chat/${c.id}`)}
          >
            <div className="conversation-title">{c.titre}</div>
            <div className="conversation-meta">{timeAgo(c.updated_at)}</div>
          </button>
        ))}
      </div>

      <div className="sidebar-user">
        <div className="sidebar-user-info">
          <div className="sidebar-user-name">{user?.username}</div>
          <div className="sidebar-user-role">{isAdmin ? "Administrateur" : "Ingénieur TMA"}</div>
        </div>
        <button className="sidebar-logout" onClick={handleLogout} title="Se déconnecter">
          ⏻
        </button>
      </div>
    </aside>
  );
}
