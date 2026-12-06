import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import { Shell } from "./components/Shell";
import { ToastProvider } from "./components/Toast";
import { LogoMark } from "./components/Icons";
import { DashboardPage } from "./pages/DashboardPage";
import { DocumentDetailPage } from "./pages/DocumentDetailPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { ExportsPage } from "./pages/ExportsPage";
import { LoginPage, SetupPage } from "./pages/AuthPages";
import { SettingsPage } from "./pages/SettingsPage";
import { UploadPage } from "./pages/UploadPage";

function NotFoundPage() {
  return (
    <div className="page not-found">
      <h1>Page not found</h1>
      <p>The page you are looking for does not exist.</p>
      <Link to="/" className="btn btn-primary">Back to dashboard</Link>
    </div>
  );
}

function Splash() {
  return (
    <div className="splash">
      <LogoMark size={62} />
      <span>Opening ReceiptForge…</span>
    </div>
  );
}

function AppRoutes() {
  const { user, setupRequired, loading } = useAuth();

  if (loading) return <Splash />;
  if (setupRequired) return <SetupPage />;
  if (!user) return <LoginPage />;

  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<DashboardPage />} />
        <Route path="documents" element={<DocumentsPage />} />
        <Route path="documents/:id" element={<DocumentDetailPage />} />
        <Route path="upload" element={<UploadPage />} />
        <Route path="exports" element={<ExportsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <AppRoutes />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
