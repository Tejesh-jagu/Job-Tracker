import { Suspense, lazy } from "react";
import { Loader2 } from "lucide-react";
import { Navigate, Route, Routes } from "react-router-dom";

import { AmbientBackground } from "@/components/layout/AmbientBackground";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { PublicOnlyRoute } from "@/components/auth/PublicOnlyRoute";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";

const ApplicationsPage = lazy(() =>
  import("@/pages/ApplicationsPage").then((m) => ({ default: m.ApplicationsPage })),
);
const CompaniesPage = lazy(() =>
  import("@/pages/CompaniesPage").then((m) => ({ default: m.CompaniesPage })),
);
const DashboardPage = lazy(() =>
  import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage })),
);
const GmailPage = lazy(() =>
  import("@/pages/GmailPage").then((m) => ({ default: m.GmailPage })),
);
const HomePage = lazy(() =>
  import("@/pages/HomePage").then((m) => ({ default: m.HomePage })),
);
const LoginPage = lazy(() =>
  import("@/pages/LoginPage").then((m) => ({ default: m.LoginPage })),
);
const RegisterPage = lazy(() =>
  import("@/pages/RegisterPage").then((m) => ({ default: m.RegisterPage })),
);
const RemindersPage = lazy(() =>
  import("@/pages/RemindersPage").then((m) => ({ default: m.RemindersPage })),
);

function RouteFallback() {
  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <div className="glass-panel flex items-center gap-2 rounded-full px-4 py-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>Loading page...</span>
      </div>
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <AmbientBackground />
      <div className="relative z-10 min-h-screen">
        <AuthProvider>
          <Suspense fallback={<RouteFallback />}>
            <Routes>
              <Route element={<PublicOnlyRoute />}>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
              </Route>

              <Route element={<ProtectedRoute />}>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/applications" element={<ApplicationsPage />} />
                <Route path="/companies" element={<CompaniesPage />} />
                <Route path="/reminders" element={<RemindersPage />} />
                <Route path="/gmail" element={<GmailPage />} />
                <Route path="/status" element={<HomePage />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </AuthProvider>
      </div>
    </ThemeProvider>
  );
}

export default App;
