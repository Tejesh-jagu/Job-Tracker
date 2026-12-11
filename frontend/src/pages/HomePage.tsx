import { useCallback, useEffect, useState } from "react";
import { Database, RefreshCw, Server } from "lucide-react";

import {
  getApiHealth,
  getDatabaseHealth,
  type ApiHealthResponse,
  type DatabaseHealthResponse,
} from "@/api/health";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

type CheckState<T> = {
  loading: boolean;
  data: T | null;
  error: string | null;
};

export function HomePage() {
  const [apiState, setApiState] = useState<CheckState<ApiHealthResponse>>({
    loading: true,
    data: null,
    error: null,
  });
  const [dbState, setDbState] = useState<CheckState<DatabaseHealthResponse>>({
    loading: true,
    data: null,
    error: null,
  });

  const runHealthChecks = useCallback(async () => {
    setApiState((prev) => ({ ...prev, loading: true, error: null }));
    setDbState((prev) => ({ ...prev, loading: true, error: null }));

    const [apiResult, dbResult] = await Promise.allSettled([
      getApiHealth(),
      getDatabaseHealth(),
    ]);

    if (apiResult.status === "fulfilled") {
      setApiState({ loading: false, data: apiResult.value, error: null });
    } else {
      setApiState({
        loading: false,
        data: null,
        error: "Unable to reach backend API",
      });
    }

    if (dbResult.status === "fulfilled") {
      setDbState({ loading: false, data: dbResult.value, error: null });
    } else {
      setDbState({
        loading: false,
        data: null,
        error: "PostgreSQL readiness check failed",
      });
    }
  }, []);

  useEffect(() => {
    void runHealthChecks();
  }, [runHealthChecks]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">System Status</h1>
            <p className="text-sm text-muted-foreground">
              Verify live connectivity between the React client, FastAPI backend, and PostgreSQL.
            </p>
          </div>
          <Button
            variant="outline"
            onClick={() => void runHealthChecks()}
            disabled={apiState.loading || dbState.loading}
          >
            <RefreshCw
              className={
                apiState.loading || dbState.loading ? "animate-spin" : undefined
              }
            />
            Refresh Status
          </Button>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="text-base">Backend API</CardTitle>
                <CardDescription>FastAPI liveness endpoint</CardDescription>
              </div>
              <Server className="h-5 w-5 text-muted-foreground" />
            </CardHeader>
            <CardContent className="space-y-3">
              {apiState.loading ? (
                <Badge variant="secondary">Checking...</Badge>
              ) : apiState.data ? (
                <div className="space-y-2">
                  <Badge variant="success">Healthy</Badge>
                  <dl className="grid grid-cols-2 gap-1 text-sm">
                    <dt className="text-muted-foreground">Service</dt>
                    <dd className="font-medium">{apiState.data.service}</dd>
                    <dt className="text-muted-foreground">Version</dt>
                    <dd className="font-medium">{apiState.data.version}</dd>
                    <dt className="text-muted-foreground">Environment</dt>
                    <dd className="font-medium">{apiState.data.environment}</dd>
                  </dl>
                </div>
              ) : (
                <div className="space-y-1">
                  <Badge variant="destructive">Offline</Badge>
                  <p className="text-sm text-muted-foreground">{apiState.error}</p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <div>
                <CardTitle className="text-base">PostgreSQL Database</CardTitle>
                <CardDescription>SQLAlchemy readiness probe</CardDescription>
              </div>
              <Database className="h-5 w-5 text-muted-foreground" />
            </CardHeader>
            <CardContent className="space-y-3">
              {dbState.loading ? (
                <Badge variant="secondary">Checking...</Badge>
              ) : dbState.data?.database === "connected" ? (
                <div className="space-y-2">
                  <Badge variant="success">Connected</Badge>
                  <p className="text-sm text-muted-foreground">
                    Database connection verified via <code className="text-foreground">SELECT 1</code>.
                  </p>
                </div>
              ) : (
                <div className="space-y-1">
                  <Badge variant="warning">Disconnected</Badge>
                  <p className="text-sm text-muted-foreground">
                    {dbState.error ?? "Database unreachable"}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
