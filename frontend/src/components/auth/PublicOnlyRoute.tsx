import { Loader2 } from "lucide-react";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";

interface LocationState {
  from?: {
    pathname?: string;
    search?: string;
  };
}

export function PublicOnlyRoute() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" />
          <span>Loading...</span>
        </div>
      </div>
    );
  }

  if (isAuthenticated) {
    const state = location.state as LocationState | null;
    const target = state?.from?.pathname
      ? `${state.from.pathname}${state.from.search ?? ""}`
      : "/";
    return <Navigate to={target} replace />;
  }

  return <Outlet />;
}

