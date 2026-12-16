import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AdminRoute, AuthProvider, ProtectedRoute } from './hooks/useAuth';
import { DashboardLayout } from './layouts/DashboardLayout';
import { LandingPage } from './pages/LandingPage';
import { LoginPage, RegisterPage } from './pages/AuthPages';
import { DashboardPage } from './pages/DashboardPage';
import { DetectionLabPage } from './pages/DetectionLabPage';
import { AudioAnalysisPage } from './pages/AudioAnalysisPage';
import { HistoryPage } from './pages/HistoryPage';
import { ThreatIntelPage } from './pages/ThreatIntelPage';
import { PreventionPage } from './pages/PreventionPage';
import { AdminPage } from './pages/AdminPage';

function WithLayout({ children }) {
  return (
    <ProtectedRoute>
      <DashboardLayout>{children}</DashboardLayout>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route
            path="/dashboard"
            element={
              <WithLayout>
                <DashboardPage />
              </WithLayout>
            }
          />
          <Route
            path="/detect"
            element={
              <WithLayout>
                <DetectionLabPage />
              </WithLayout>
            }
          />
          <Route
            path="/analysis"
            element={
              <WithLayout>
                <AudioAnalysisPage />
              </WithLayout>
            }
          />
          <Route
            path="/analysis/:id"
            element={
              <WithLayout>
                <AudioAnalysisPage />
              </WithLayout>
            }
          />
          <Route
            path="/history"
            element={
              <WithLayout>
                <HistoryPage />
              </WithLayout>
            }
          />
          <Route
            path="/threat-intel"
            element={
              <WithLayout>
                <ThreatIntelPage />
              </WithLayout>
            }
          />
          <Route
            path="/prevention"
            element={
              <WithLayout>
                <PreventionPage />
              </WithLayout>
            }
          />
          <Route
            path="/admin"
            element={
              <AdminRoute>
                <DashboardLayout>
                  <AdminPage />
                </DashboardLayout>
              </AdminRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
