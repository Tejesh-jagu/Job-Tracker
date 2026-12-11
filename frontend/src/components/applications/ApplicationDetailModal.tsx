import { useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  Calendar,
  Clock,
  ExternalLink,
  FileText,
  Loader2,
  MapPin,
  Pencil,
} from "lucide-react";

import {
  APPLICATION_STATUSES,
  getApplicationDetail,
  updateApplication,
  type ApplicationStatus,
  type JobApplication,
  type JobApplicationDetail,
} from "@/api/applications";
import { extractApiErrorMessage } from "@/api/client";
import { formatSalaryRange } from "@/components/applications/ApplicationsTable";
import { StatusBadge } from "@/components/applications/StatusBadge";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

interface ApplicationDetailModalProps {
  applicationId: string | null;
  onClose: () => void;
  onEdit: (application: JobApplication) => void;
  onUpdated: (updated: JobApplication) => void;
}

export function ApplicationDetailModal({
  applicationId,
  onClose,
  onEdit,
  onUpdated,
}: ApplicationDetailModalProps) {
  const [detail, setDetail] = useState<JobApplicationDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [nextStatus, setNextStatus] = useState<ApplicationStatus>("Applied");
  const [statusNote, setStatusNote] = useState("");
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  useEffect(() => {
    if (!applicationId) {
      setDetail(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);
    setStatusError(null);
    setStatusNote("");

    void getApplicationDetail(applicationId)
      .then((data) => {
        if (!cancelled) {
          setDetail(data);
          setNextStatus(data.status);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(extractApiErrorMessage(err, "Unable to load application details."));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [applicationId]);

  const handleStatusUpdate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!detail || nextStatus === detail.status) return;

    setUpdatingStatus(true);
    setStatusError(null);
    try {
      const updated = await updateApplication(detail.id, {
        status: nextStatus,
        status_note: statusNote.trim() || null,
      });
      setDetail(updated);
      setStatusNote("");
      onUpdated(updated);
    } catch (err) {
      setStatusError(extractApiErrorMessage(err, "Unable to update status."));
    } finally {
      setUpdatingStatus(false);
    }
  };

  const careerUrl = detail ? detail.career_url || detail.company.careers_url : null;
  const salary = detail ? formatSalaryRange(detail) : null;

  return (
    <Dialog open={applicationId !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-3xl" onClose={onClose}>
        {loading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>Loading application details...</span>
          </div>
        ) : error ? (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        ) : detail ? (
          <div className="space-y-6">
            <DialogHeader className="mb-0">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <DialogTitle className="text-xl">{detail.job_title}</DialogTitle>
                  <DialogDescription className="text-base font-medium text-foreground">
                    {detail.company.name}
                  </DialogDescription>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={detail.status} />
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      onClose();
                      onEdit(detail);
                    }}
                  >
                    <Pencil />
                    Edit
                  </Button>
                </div>
              </div>
            </DialogHeader>

            <div className="grid gap-3 rounded-lg border bg-muted/20 p-4 text-sm sm:grid-cols-2">
              <div className="flex items-center gap-2">
                <Calendar className="h-4 w-4 text-muted-foreground" />
                <span className="text-muted-foreground">Applied:</span>
                <span className="font-medium">{detail.applied_at}</span>
              </div>

              {detail.follow_up_at ? (
                <div className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Follow-up:</span>
                  <span className="font-medium">{detail.follow_up_at}</span>
                </div>
              ) : null}

              <div className="flex items-center gap-2">
                <Badge variant="outline">{detail.job_type}</Badge>
                <Badge variant="outline">{detail.work_mode}</Badge>
              </div>

              {detail.location ? (
                <div className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Location:</span>
                  <span className="font-medium">{detail.location}</span>
                </div>
              ) : null}

              {detail.resume_version ? (
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Resume:</span>
                  <span className="font-medium">{detail.resume_version}</span>
                </div>
              ) : null}

              {salary ? (
                <div className="sm:col-span-2">
                  <span className="text-muted-foreground">Compensation: </span>
                  <span className="font-medium">{salary}</span>
                </div>
              ) : null}

              <div className="flex flex-wrap gap-4 sm:col-span-2">
                {detail.job_url ? (
                  <a
                    href={detail.job_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    Job Description URL
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                ) : null}
                {careerUrl ? (
                  <a
                    href={careerUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    Company Careers URL
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                ) : null}
                {detail.company.website_url ? (
                  <a
                    href={detail.company.website_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    Company Website
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                ) : null}
              </div>
            </div>

            <div className="space-y-1.5">
              <h3 className="text-sm font-semibold">Personal Notes</h3>
              <p className="whitespace-pre-wrap rounded-lg border bg-background p-3 text-sm text-muted-foreground">
                {detail.notes || "No personal notes recorded yet."}
              </p>
            </div>

            <form
              onSubmit={handleStatusUpdate}
              className="space-y-3 rounded-lg border bg-muted/20 p-4"
            >
              <h3 className="text-sm font-semibold">Update Application Status</h3>
              {statusError ? (
                <p className="text-xs text-destructive">{statusError}</p>
              ) : null}
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <Label htmlFor="detail-status-select" className="sr-only">
                    New Status
                  </Label>
                  <Select
                    id="detail-status-select"
                    value={nextStatus}
                    onChange={(e) => setNextStatus(e.target.value as ApplicationStatus)}
                  >
                    {APPLICATION_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="sm:col-span-2 flex gap-2">
                  <Input
                    aria-label="Status update note"
                    placeholder="Optional note (e.g. Technical interview scheduled)"
                    value={statusNote}
                    onChange={(e) => setStatusNote(e.target.value)}
                  />
                  <Button
                    type="submit"
                    size="sm"
                    disabled={updatingStatus || nextStatus === detail.status}
                  >
                    {updatingStatus ? <Loader2 className="animate-spin" /> : "Update"}
                  </Button>
                </div>
              </div>
            </form>

            <div className="space-y-3">
              <h3 className="text-sm font-semibold">Status History</h3>
              {detail.status_history.length === 0 ? (
                <p className="text-sm text-muted-foreground">No status history recorded.</p>
              ) : (
                <ol className="space-y-3 border-l-2 border-border pl-4">
                  {detail.status_history.map((entry) => (
                    <li key={entry.id} className="space-y-1 text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        {entry.from_status ? (
                          <>
                            <StatusBadge status={entry.from_status} />
                            <span className="text-xs text-muted-foreground">→</span>
                          </>
                        ) : null}
                        <StatusBadge status={entry.to_status} />
                        <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                          <Clock className="h-3 w-3" />
                          {new Date(entry.changed_at).toLocaleString()}
                        </span>
                      </div>
                      {entry.note ? (
                        <p className="text-xs text-muted-foreground">{entry.note}</p>
                      ) : null}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
