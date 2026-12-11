import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CheckCircle2,
  Loader2,
  Mail,
  RefreshCw,
  ShieldCheck,
  Unplug,
  X,
} from "lucide-react";
import { useSearchParams } from "react-router-dom";

import {
  APPLICATION_STATUSES,
  listApplications,
  type ApplicationStatus,
  type JobApplication,
} from "@/api/applications";
import { extractApiErrorMessage } from "@/api/client";
import {
  confirmGmailSuggestion,
  connectGmail,
  disconnectGmail,
  dismissGmailSuggestion,
  getGmailStatus,
  listGmailSuggestions,
  syncGmail,
  type GmailStatusResponse,
  type GmailSuggestionItem,
  type GmailSyncResponse,
} from "@/api/gmail";
import { StatusBadge } from "@/components/applications/StatusBadge";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

const CLASSIFICATION_LABELS: Record<string, string> = {
  application_confirmation: "Application Confirmation",
  under_review: "Under Review",
  shortlisting: "Shortlisting",
  interview_invitation: "Interview Invitation",
  offer_email: "Offer Email",
  rejection_email: "Rejection Email",
};

type ReviewTab = "pending" | "confirmed" | "dismissed" | "all";

export function GmailPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [statusData, setStatusData] = useState<GmailStatusResponse | null>(null);
  const [suggestions, setSuggestions] = useState<GmailSuggestionItem[]>([]);
  const [applications, setApplications] = useState<JobApplication[]>([]);
  const [activeTab, setActiveTab] = useState<ReviewTab>("pending");

  const [selectedAppIds, setSelectedAppIds] = useState<Record<string, string>>({});
  const [selectedStatuses, setSelectedStatuses] = useState<Record<string, ApplicationStatus>>({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [syncSummary, setSyncSummary] = useState<GmailSyncResponse | null>(null);

  const [connecting, setConnecting] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [actionId, setActionId] = useState<string | null>(null);
  const [disconnectOpen, setDisconnectOpen] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);

  useEffect(() => {
    const connectedParam = searchParams.get("connected");
    const oauthErrorParam = searchParams.get("oauth_error");
    if (connectedParam === "true") {
      setNotice("Gmail connected successfully with read-only access.");
      setSearchParams({}, { replace: true });
    } else if (oauthErrorParam) {
      setError(`Google authorization was not completed (${oauthErrorParam}).`);
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [gmailStatus, suggestionList, appsResp] = await Promise.all([
        getGmailStatus(),
        listGmailSuggestions(activeTab),
        listApplications({ page: 1, page_size: 100 }),
      ]);
      setStatusData(gmailStatus);
      setSuggestions(suggestionList);
      setApplications(appsResp.items);

      setSelectedAppIds((prev) => {
        const next = { ...prev };
        for (const item of suggestionList) {
          if (!next[item.id] && item.matched_application_id) {
            next[item.id] = item.matched_application_id;
          }
        }
        return next;
      });
      setSelectedStatuses((prev) => {
        const next = { ...prev };
        for (const item of suggestionList) {
          if (!next[item.id] && item.suggested_status) {
            next[item.id] = item.suggested_status;
          }
        }
        return next;
      });
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load Gmail integration status."));
    } finally {
      setLoading(false);
    }
  }, [activeTab]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleConnect = async () => {
    setConnecting(true);
    setError(null);
    try {
      const res = await connectGmail();
      window.location.assign(res.authorization_url);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to initiate Google OAuth."));
      setConnecting(false);
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    setError(null);
    setNotice(null);
    try {
      const res = await syncGmail();
      setSyncSummary(res);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Gmail synchronization failed."));
    } finally {
      setSyncing(false);
    }
  };

  const handleConfirm = async (item: GmailSuggestionItem) => {
    const applicationId = selectedAppIds[item.id] || item.matched_application_id || "";
    const status = selectedStatuses[item.id] || item.suggested_status || null;
    if (!applicationId) {
      setError("Please select a job application before confirming the update.");
      return;
    }

    setActionId(item.id);
    setError(null);
    try {
      await confirmGmailSuggestion(item.id, {
        application_id: applicationId,
        status,
      });
      setNotice(`Confirmed status update for "${item.subject}".`);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to confirm suggestion."));
    } finally {
      setActionId(null);
    }
  };

  const handleDismiss = async (item: GmailSuggestionItem) => {
    setActionId(item.id);
    setError(null);
    try {
      await dismissGmailSuggestion(item.id);
      setNotice(`Dismissed suggestion for "${item.subject}".`);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to dismiss suggestion."));
    } finally {
      setActionId(null);
    }
  };

  const handleDisconnect = async () => {
    setDisconnecting(true);
    setError(null);
    try {
      const res = await disconnectGmail();
      setDisconnectOpen(false);
      setSyncSummary(null);
      setNotice(`${res.message} (${res.deleted_emails_count} synced records removed).`);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to disconnect Gmail."));
    } finally {
      setDisconnecting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Gmail Integration</h1>
            <p className="text-sm text-muted-foreground">
              Optional read-only Gmail sync to detect recruitment updates and suggest status changes for your review.
            </p>
          </div>
          {statusData?.connected ? (
            <Badge variant="success">Connected</Badge>
          ) : (
            <Badge variant="secondary">Disconnected</Badge>
          )}
        </div>

        {notice ? (
          <Alert className="border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-300" />
            <span>{notice}</span>
          </Alert>
        ) : null}

        {error ? (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        ) : null}

        {/* Connection Status Card */}
        <Card>
          <CardHeader>
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div className="space-y-1">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Mail className="h-4 w-4 text-muted-foreground" />
                  Google OAuth 2.0 Connection Status
                </CardTitle>
                <CardDescription>
                  Uses minimum <code className="text-foreground">gmail.readonly</code> scope. Refresh tokens are encrypted at rest; passwords are never stored.
                </CardDescription>
              </div>

              {statusData?.connected ? (
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void handleSync()}
                    disabled={syncing}
                  >
                    <RefreshCw className={syncing ? "animate-spin" : undefined} />
                    {syncing ? "Syncing..." : "Sync Now"}
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => setDisconnectOpen(true)}
                  >
                    <Unplug />
                    Disconnect Gmail
                  </Button>
                </div>
              ) : (
                <Button
                  onClick={() => void handleConnect()}
                  disabled={connecting || loading || !statusData?.oauth_configured}
                >
                  {connecting ? (
                    <>
                      <Loader2 className="animate-spin" />
                      Redirecting...
                    </>
                  ) : (
                    "Connect Gmail"
                  )}
                </Button>
              )}
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            {loading && !statusData ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Checking Gmail connection...</span>
              </div>
            ) : statusData ? (
              <>
                {!statusData.oauth_configured ? (
                  <Alert className="border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" />
                    <div className="text-xs">
                      <p className="font-semibold">Google OAuth credentials not configured</p>
                      <p className="mt-0.5">
                        Configure <code className="font-mono">GOOGLE_CLIENT_ID</code>,{" "}
                        <code className="font-mono">GOOGLE_CLIENT_SECRET</code>, and{" "}
                        <code className="font-mono">GMAIL_TOKEN_ENCRYPTION_KEY</code> in{" "}
                        <code className="font-mono">backend/.env</code> to enable live Gmail OAuth authorization.
                      </p>
                    </div>
                  </Alert>
                ) : null}

                {statusData.connected ? (
                  <dl className="grid gap-3 rounded-lg border bg-muted/20 p-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                    <div>
                      <dt className="text-xs text-muted-foreground">Connected Account</dt>
                      <dd className="font-medium">{statusData.gmail_email || "Connected"}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-muted-foreground">Last Synced</dt>
                      <dd className="font-medium">
                        {statusData.last_synced_at
                          ? new Date(statusData.last_synced_at).toLocaleString()
                          : "Not synced yet"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-muted-foreground">Pending Suggestions</dt>
                      <dd className="font-medium">{statusData.pending_suggestions_count}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-muted-foreground">Total Processed Emails</dt>
                      <dd className="font-medium">{statusData.total_synced_emails}</dd>
                    </div>
                  </dl>
                ) : (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <ShieldCheck className="h-4 w-4" />
                    <span>
                      Detected recruitment emails only generate suggestions. Your manually set application statuses are never overwritten automatically.
                    </span>
                  </div>
                )}

                {statusData.last_sync_error ? (
                  <p className="text-xs text-destructive">
                    Last sync error: {statusData.last_sync_error}
                  </p>
                ) : null}

                {syncSummary ? (
                  <p className="text-xs text-muted-foreground">
                    Sync completed: {syncSummary.fetched_messages} new messages scanned,{" "}
                    {syncSummary.recruitment_detected} recruitment updates detected,{" "}
                    {syncSummary.skipped_duplicates} duplicates skipped.
                  </p>
                ) : null}
              </>
            ) : null}
          </CardContent>
        </Card>

        {/* Suggestions Review Queue */}
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-lg font-semibold tracking-tight">
                Detected Recruitment Emails
              </h2>
              <p className="text-xs text-muted-foreground">
                Review each detected status suggestion and confirm or dismiss it manually.
              </p>
            </div>

            <div className="inline-flex rounded-md border bg-muted/40 p-0.5">
              {(["pending", "confirmed", "dismissed", "all"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setActiveTab(tab)}
                  className={
                    activeTab === tab
                      ? "rounded-xs bg-background px-3 py-1 text-xs font-medium capitalize shadow-xs"
                      : "px-3 py-1 text-xs capitalize text-muted-foreground hover:text-foreground"
                  }
                >
                  {tab}
                </button>
              ))}
            </div>
          </div>

          {suggestions.length === 0 ? (
            <Card className="p-10 text-center">
              <p className="text-sm text-muted-foreground">
                {activeTab === "pending"
                  ? "No pending email suggestions to review."
                  : `No ${activeTab} recruitment emails found.`}
              </p>
            </Card>
          ) : (
            <div className="space-y-4">
              {suggestions.map((item) => {
                const chosenAppId = selectedAppIds[item.id] ?? item.matched_application_id ?? "";
                const chosenStatus =
                  selectedStatuses[item.id] ?? item.suggested_status ?? "Received";
                const isBusy = actionId === item.id;

                return (
                  <Card key={item.id}>
                    <CardContent className="space-y-4 pt-6">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-semibold">{item.subject}</h3>
                            {item.classification ? (
                              <Badge variant="outline">
                                {CLASSIFICATION_LABELS[item.classification] ?? item.classification}
                              </Badge>
                            ) : null}
                            {item.suggested_status ? (
                              <StatusBadge status={item.suggested_status} />
                            ) : null}
                          </div>
                          <p className="text-xs text-muted-foreground">
                            From: {item.sender} • Received{" "}
                            {new Date(item.received_at).toLocaleString()}
                          </p>
                        </div>

                        <Badge
                          variant={
                            item.review_status === "confirmed"
                              ? "success"
                              : item.review_status === "dismissed"
                                ? "secondary"
                                : "warning"
                          }
                        >
                          {item.review_status}
                        </Badge>
                      </div>

                      {item.snippet || item.body_preview ? (
                        <p className="rounded-md border bg-muted/20 p-3 text-sm text-muted-foreground">
                          {item.body_preview || item.snippet}
                        </p>
                      ) : null}

                      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        {item.matched_company_name ? (
                          <span>
                            Detected company:{" "}
                            <strong className="text-foreground">{item.matched_company_name}</strong>
                          </span>
                        ) : null}
                        {item.match_confidence ? (
                          <Badge variant="outline">Confidence: {item.match_confidence}</Badge>
                        ) : null}
                        {item.match_reason ? <span>• {item.match_reason}</span> : null}
                      </div>

                      {item.review_status === "pending" ? (
                        <div className="grid gap-3 rounded-lg border bg-muted/10 p-3.5 md:grid-cols-12 md:items-end">
                          <div className="space-y-1.5 md:col-span-5">
                            <Label htmlFor={`match-app-${item.id}`} className="text-xs">
                              Target Application
                            </Label>
                            <Select
                              id={`match-app-${item.id}`}
                              value={chosenAppId}
                              onChange={(e) =>
                                setSelectedAppIds((prev) => ({
                                  ...prev,
                                  [item.id]: e.target.value,
                                }))
                              }
                            >
                              <option value="">Select an application...</option>
                              {applications.map((app) => (
                                <option key={app.id} value={app.id}>
                                  {app.company.name} — {app.job_title} ({app.status})
                                </option>
                              ))}
                            </Select>
                          </div>

                          <div className="space-y-1.5 md:col-span-3">
                            <Label htmlFor={`match-status-${item.id}`} className="text-xs">
                              Suggested Status
                            </Label>
                            <Select
                              id={`match-status-${item.id}`}
                              value={chosenStatus}
                              onChange={(e) =>
                                setSelectedStatuses((prev) => ({
                                  ...prev,
                                  [item.id]: e.target.value as ApplicationStatus,
                                }))
                              }
                            >
                              {APPLICATION_STATUSES.map((st) => (
                                <option key={st} value={st}>
                                  {st}
                                </option>
                              ))}
                            </Select>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 md:col-span-4 md:justify-end">
                            <Button
                              size="sm"
                              onClick={() => void handleConfirm(item)}
                              disabled={isBusy || !chosenAppId}
                            >
                              {isBusy ? <Loader2 className="animate-spin" /> : <Check />}
                              Confirm Update
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => void handleDismiss(item)}
                              disabled={isBusy}
                            >
                              <X />
                              Dismiss
                            </Button>
                          </div>
                        </div>
                      ) : item.matched_application ? (
                        <p className="text-xs text-muted-foreground">
                          Linked application:{" "}
                          <strong className="text-foreground">
                            {item.matched_application.company_name} —{" "}
                            {item.matched_application.job_title}
                          </strong>{" "}
                          ({item.matched_application.status})
                        </p>
                      ) : null}
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Disconnect Confirmation Dialog */}
      <Dialog open={disconnectOpen} onOpenChange={setDisconnectOpen}>
        <DialogContent className="max-w-md" onClose={() => setDisconnectOpen(false)}>
          <DialogHeader>
            <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
              <AlertTriangle className="h-5 w-5" />
            </div>
            <DialogTitle>Disconnect Gmail?</DialogTitle>
            <DialogDescription>
              This will revoke your Gmail OAuth token, stop scheduled synchronization, and permanently delete all synced email records and suggestions from JobTrack. Your job applications will remain intact.
            </DialogDescription>
          </DialogHeader>

          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setDisconnectOpen(false)}
              disabled={disconnecting}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => void handleDisconnect()}
              disabled={disconnecting}
            >
              {disconnecting ? (
                <>
                  <Loader2 className="animate-spin" />
                  Disconnecting...
                </>
              ) : (
                "Disconnect & Delete Data"
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}

