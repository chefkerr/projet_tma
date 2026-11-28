const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000/api";
const TOKEN_STORAGE_KEY = "tma_auth_token";

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

function getToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) {
    headers["Authorization"] = `Token ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });

  let data = null;
  try {
    data = await response.json();
  } catch {
    // réponse sans corps JSON (rare, ex. 204)
  }

  if (response.status === 401) {
    // Token invalide/expiré -- on nettoie et on force une reconnexion
    setToken(null);
  }

  if (!response.ok) {
    const message = data?.erreur || data?.detail || `Erreur ${response.status}`;
    throw new ApiError(message, response.status, data);
  }
  return data;
}

export const api = {
  // --- Authentification ---
  login: (username, password) =>
    request("/auth/login/", { method: "POST", body: JSON.stringify({ username, password }) }),

  logout: () => request("/auth/logout/", { method: "POST" }),

  me: () => request("/auth/me/"),

  // --- Chat ---
  sendMessage: (conversationId, message) =>
    request("/chat/", {
      method: "POST",
      body: JSON.stringify({ conversation_id: conversationId, message }),
    }),

  listConversations: () => request("/conversations/"),

  getConversation: (id) => request(`/conversations/${id}/`),

  // --- Formulaire de renforcement RAG ---
  createIncident: (payload) =>
    request("/incidents/", { method: "POST", body: JSON.stringify(payload) }),

  listIncidents: (statusFilter = "en_attente") =>
    request(`/incidents/?status=${statusFilter}`),

  mesIncidents: (statusFilter = "all") =>
    request(`/incidents/mes-soumissions/?status=${statusFilter}`),

  validerIncident: (id, validatedBy) =>
    request(`/incidents/${id}/valider/`, {
      method: "POST",
      body: JSON.stringify({ validated_by: validatedBy }),
    }),

  rejeterIncident: (id, reason) =>
    request(`/incidents/${id}/rejeter/`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  // --- Tableau de bord admin ---
  adminStats: () => request("/admin/stats/"),
};

export { ApiError, getToken, setToken };
