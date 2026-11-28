import { useState, useCallback } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import ChatPage from "./pages/ChatPage";
import NewIncidentPage from "./pages/NewIncidentPage";
import MesSoumissionsPage from "./pages/MesSoumissionsPage";
import AdminValidationPage from "./pages/AdminValidationPage";
import MonitoringPage from "./pages/MonitoringPage";
import LoginPage from "./pages/LoginPage";
import { AuthProvider, useAuth } from "./auth/AuthContext";

function ProtectedRoute({ children, adminOnly = false }) {
  const { user, loading, isAdmin } = useAuth();

  if (loading) {
    return <div className="empty-state">Chargement...</div>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (adminOnly && !isAdmin) {
    return <Navigate to="/" replace />;
  }
  return children;
}

function AppShell() {
  const [refreshKey, setRefreshKey] = useState(0);
  const bumpRefresh = useCallback(() => setRefreshKey((k) => k + 1), []);
  const { user } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <div className="app-shell">
              <Sidebar refreshKey={refreshKey} />
              <div className="main-panel">
                <Routes>
                  <Route path="/" element={<ChatPage onConversationChanged={bumpRefresh} />} />
                  <Route path="/chat/:id" element={<ChatPage onConversationChanged={bumpRefresh} />} />
                  <Route path="/incidents/nouveau" element={<NewIncidentPage />} />
                  <Route path="/incidents/mes-soumissions" element={<MesSoumissionsPage />} />
                  <Route
                    path="/admin/validation"
                    element={
                      <ProtectedRoute adminOnly>
                        <AdminValidationPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/admin/monitoring"
                    element={
                      <ProtectedRoute adminOnly>
                        <MonitoringPage />
                      </ProtectedRoute>
                    }
                  />
                </Routes>
              </div>
            </div>
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
