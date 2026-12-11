import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, AlertTriangle, Loader2 } from "lucide-react";

import {
  APPLICATION_STATUSES,
  JOB_TYPES,
  WORK_MODES,
  checkDuplicateApplications,
  createApplication,
  updateApplication,
  type ApplicationStatus,
  type DuplicateApplicationMatch,
  type JobApplication,
  type JobType,
  type WorkMode,
} from "@/api/applications";
import { extractApiErrorMessage } from "@/api/client";
import type { Company } from "@/api/companies";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

interface ApplicationFormModalProps {
  open: boolean;
  application: JobApplication | null;
  companies: Company[];
  onClose: () => void;
  onSaved: (saved: JobApplication) => Promise<void> | void;
}

interface FormErrors {
  company?: string;
  jobTitle?: string;
  careerUrl?: string;
  jobUrl?: string;
  salary?: string;
}

function getTodayDateString(): string {
  return new Date().toISOString().slice(0, 10);
}

function isValidHttpUrl(value: string): boolean {
  if (!value.trim()) return true;
  return value.trim().startsWith("http://") || value.trim().startsWith("https://");
}

export function ApplicationFormModal({
  open,
  application,
  companies,
  onClose,
  onSaved,
}: ApplicationFormModalProps) {
  const isEditing = application !== null;

  const [companyMode, setCompanyMode] = useState<"existing" | "new">("new");
  const [companyId, setCompanyId] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [companyCareersUrl, setCompanyCareersUrl] = useState("");

  const [jobTitle, setJobTitle] = useState("");
  const [status, setStatus] = useState<ApplicationStatus>("Applied");
  const [jobType, setJobType] = useState<JobType>("Full-time");
  const [workMode, setWorkMode] = useState<WorkMode>("Remote");
  const [appliedAt, setAppliedAt] = useState(getTodayDateString());
  const [followUpAt, setFollowUpAt] = useState("");
  const [careerUrl, setCareerUrl] = useState("");
  const [jobUrl, setJobUrl] = useState("");
  const [resumeVersion, setResumeVersion] = useState("");
  const [location, setLocation] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [salaryMax, setSalaryMax] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [notes, setNotes] = useState("");
  const [statusNote, setStatusNote] = useState("");

  const [duplicates, setDuplicates] = useState<DuplicateApplicationMatch[]>([]);
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;

    setErrors({});
    setServerError(null);
    setDuplicates([]);
    setStatusNote("");

    if (application) {
      setCompanyMode("existing");
      setCompanyId(application.company_id);
      setCompanyName(application.company.name);
      setCompanyCareersUrl(application.company.careers_url ?? "");
      setJobTitle(application.job_title);
      setStatus(application.status);
      setJobType(application.job_type);
      setWorkMode(application.work_mode);
      setAppliedAt(application.applied_at);
      setFollowUpAt(application.follow_up_at ?? "");
      setCareerUrl(application.career_url ?? "");
      setJobUrl(application.job_url ?? "");
      setResumeVersion(application.resume_version ?? "");
      setLocation(application.location ?? "");
      setSalaryMin(application.salary_min !== null ? String(application.salary_min) : "");
      setSalaryMax(application.salary_max !== null ? String(application.salary_max) : "");
      setCurrency(application.currency);
      setNotes(application.notes ?? "");
    } else {
      const hasCompanies = companies.length > 0;
      setCompanyMode(hasCompanies ? "existing" : "new");
      setCompanyId(hasCompanies ? companies[0].id : "");
      setCompanyName("");
      setCompanyCareersUrl("");
      setJobTitle("");
      setStatus("Applied");
      setJobType("Full-time");
      setWorkMode("Remote");
      setAppliedAt(getTodayDateString());
      setFollowUpAt("");
      setCareerUrl(hasCompanies ? (companies[0].careers_url ?? "") : "");
      setJobUrl("");
      setResumeVersion("");
      setLocation("");
      setSalaryMin("");
      setSalaryMax("");
      setCurrency("USD");
      setNotes("");
    }
  }, [open, application, companies]);

  useEffect(() => {
    if (!open) return;

    const selectedCompany = companies.find((c) => c.id === companyId);
    const activeCompanyName =
      companyMode === "existing" ? (selectedCompany?.name ?? "") : companyName.trim();
    const trimmedTitle = jobTitle.trim();
    const trimmedUrl = jobUrl.trim();

    if ((!activeCompanyName || !trimmedTitle) && !trimmedUrl) {
      setDuplicates([]);
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(() => {
      void checkDuplicateApplications({
        company_id: companyMode === "existing" ? companyId : undefined,
        company_name: activeCompanyName || undefined,
        job_title: trimmedTitle || undefined,
        job_url: isValidHttpUrl(trimmedUrl) ? trimmedUrl : undefined,
        exclude_application_id: application?.id,
      })
        .then((res) => {
          if (!cancelled) {
            setDuplicates(res.matches);
          }
        })
        .catch(() => {
          if (!cancelled) {
            setDuplicates([]);
          }
        });
    }, 250);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [open, companyMode, companyId, companyName, jobTitle, jobUrl, companies, application?.id]);

  const handleExistingCompanyChange = (nextId: string) => {
    setCompanyId(nextId);
    const selected = companies.find((c) => c.id === nextId);
    if (selected?.careers_url && !careerUrl.trim()) {
      setCareerUrl(selected.careers_url);
    }
  };

  const validate = (): boolean => {
    const nextErrors: FormErrors = {};

    if (companyMode === "existing") {
      if (!companyId) {
        nextErrors.company = "Please select a company.";
      }
    } else if (!companyName.trim()) {
      nextErrors.company = "Company name is required.";
    }

    if (!jobTitle.trim()) {
      nextErrors.jobTitle = "Job title is required.";
    }

    if (!isValidHttpUrl(careerUrl)) {
      nextErrors.careerUrl = "Career URL must start with http:// or https://.";
    }
    if (!isValidHttpUrl(companyCareersUrl)) {
      nextErrors.careerUrl = "Company careers URL must start with http:// or https://.";
    }
    if (!isValidHttpUrl(jobUrl)) {
      nextErrors.jobUrl = "Job URL must start with http:// or https://.";
    }

    const parsedMin = salaryMin.trim() ? Number(salaryMin) : null;
    const parsedMax = salaryMax.trim() ? Number(salaryMax) : null;
    if (
      (parsedMin !== null && (Number.isNaN(parsedMin) || parsedMin < 0)) ||
      (parsedMax !== null && (Number.isNaN(parsedMax) || parsedMax < 0))
    ) {
      nextErrors.salary = "Salary values must be non-negative numbers.";
    } else if (parsedMin !== null && parsedMax !== null && parsedMax < parsedMin) {
      nextErrors.salary = "Max salary must be greater than or equal to min salary.";
    }

    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);
    if (!validate()) return;

    const parsedMin = salaryMin.trim() ? Number(salaryMin) : null;
    const parsedMax = salaryMax.trim() ? Number(salaryMax) : null;

    setSubmitting(true);
    try {
      let saved: JobApplication;
      if (isEditing && application) {
        saved = await updateApplication(application.id, {
          company_id: companyId,
          job_title: jobTitle.trim(),
          status,
          job_type: jobType,
          work_mode: workMode,
          applied_at: appliedAt || undefined,
          follow_up_at: followUpAt || null,
          career_url: careerUrl.trim() || null,
          job_url: jobUrl.trim() || null,
          resume_version: resumeVersion.trim() || null,
          location: location.trim() || null,
          salary_min: parsedMin,
          salary_max: parsedMax,
          currency: currency.trim().toUpperCase() || "USD",
          notes: notes.trim() || null,
          status_note: statusNote.trim() || null,
        });
      } else {
        saved = await createApplication({
          company_id: companyMode === "existing" ? companyId : undefined,
          company_name: companyMode === "new" ? companyName.trim() : undefined,
          company_careers_url:
            companyMode === "new" ? companyCareersUrl.trim() || null : undefined,
          job_title: jobTitle.trim(),
          status,
          job_type: jobType,
          work_mode: workMode,
          applied_at: appliedAt || null,
          follow_up_at: followUpAt || null,
          career_url: careerUrl.trim() || null,
          job_url: jobUrl.trim() || null,
          resume_version: resumeVersion.trim() || null,
          location: location.trim() || null,
          salary_min: parsedMin,
          salary_max: parsedMax,
          currency: currency.trim().toUpperCase() || "USD",
          notes: notes.trim() || null,
          status_note: statusNote.trim() || null,
        });
      }

      await onSaved(saved);
      onClose();
    } catch (error) {
      setServerError(extractApiErrorMessage(error, "Unable to save application."));
    } finally {
      setSubmitting(false);
    }
  };

  const statusChangedWhileEditing = isEditing && application && status !== application.status;

  return (
    <Dialog open={open} onOpenChange={(nextOpen) => !nextOpen && onClose()}>
      <DialogContent onClose={onClose}>
        <DialogHeader>
          <DialogTitle>
            {isEditing ? "Edit Job Application" : "Add Job Application"}
          </DialogTitle>
          <DialogDescription>
            {isEditing
              ? "Update application details, resume version, links, or status."
              : "Record a new job application and automatically start its status history."}
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {serverError ? (
            <Alert variant="destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{serverError}</span>
            </Alert>
          ) : null}

          {duplicates.length > 0 ? (
            <Alert className="border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" />
              <div className="space-y-1 text-xs">
                <p className="font-semibold">
                  Possible duplicate application detected ({duplicates.length})
                </p>
                <ul className="list-disc space-y-0.5 pl-4">
                  {duplicates.map((match) => (
                    <li key={match.id}>
                      {match.company_name} — {match.job_title} ({match.status}, applied{" "}
                      {match.applied_at}) • {match.match_reason}
                    </li>
                  ))}
                </ul>
              </div>
            </Alert>
          ) : null}

          {/* Company selection or inline creation */}
          <div className="space-y-2 rounded-lg border bg-muted/20 p-3.5">
            <div className="flex items-center justify-between gap-2">
              <Label htmlFor={companyMode === "existing" ? "app-company-select" : "app-company-name"}>
                Company
              </Label>
              {!isEditing && companies.length > 0 ? (
                <button
                  type="button"
                  onClick={() =>
                    setCompanyMode((prev) => (prev === "existing" ? "new" : "existing"))
                  }
                  className="text-xs font-medium text-primary hover:underline"
                >
                  {companyMode === "existing" ? "+ Add new company" : "Select existing company"}
                </button>
              ) : null}
            </div>

            {companyMode === "existing" ? (
              <Select
                id="app-company-select"
                value={companyId}
                onChange={(e) => handleExistingCompanyChange(e.target.value)}
              >
                {companies.map((comp) => (
                  <option key={comp.id} value={comp.id}>
                    {comp.name}
                  </option>
                ))}
              </Select>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Input
                    id="app-company-name"
                    placeholder="e.g. Stripe"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                  />
                </div>
                <div>
                  <Input
                    id="app-company-careers-url"
                    type="url"
                    placeholder="Company careers URL (https://...)"
                    value={companyCareersUrl}
                    onChange={(e) => setCompanyCareersUrl(e.target.value)}
                  />
                </div>
              </div>
            )}
            {errors.company ? (
              <p className="text-xs text-destructive">{errors.company}</p>
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="app-job-title">Job Title *</Label>
              <Input
                id="app-job-title"
                placeholder="e.g. Senior Full-Stack Engineer"
                value={jobTitle}
                onChange={(e) => setJobTitle(e.target.value)}
              />
              {errors.jobTitle ? (
                <p className="text-xs text-destructive">{errors.jobTitle}</p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-status">Status</Label>
              <Select
                id="app-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as ApplicationStatus)}
              >
                {APPLICATION_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-applied-at">Applied Date</Label>
              <Input
                id="app-applied-at"
                type="date"
                value={appliedAt}
                onChange={(e) => setAppliedAt(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-job-type">Job Type</Label>
              <Select
                id="app-job-type"
                value={jobType}
                onChange={(e) => setJobType(e.target.value as JobType)}
              >
                {JOB_TYPES.map((jt) => (
                  <option key={jt} value={jt}>
                    {jt}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-work-mode">Work Mode</Label>
              <Select
                id="app-work-mode"
                value={workMode}
                onChange={(e) => setWorkMode(e.target.value as WorkMode)}
              >
                {WORK_MODES.map((wm) => (
                  <option key={wm} value={wm}>
                    {wm}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-job-url">Job Description URL</Label>
              <Input
                id="app-job-url"
                type="url"
                placeholder="https://company.com/jobs/123"
                value={jobUrl}
                onChange={(e) => setJobUrl(e.target.value)}
              />
              {errors.jobUrl ? (
                <p className="text-xs text-destructive">{errors.jobUrl}</p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-career-url">Company Career Page URL</Label>
              <Input
                id="app-career-url"
                type="url"
                placeholder="https://company.com/careers"
                value={careerUrl}
                onChange={(e) => setCareerUrl(e.target.value)}
              />
              {errors.careerUrl ? (
                <p className="text-xs text-destructive">{errors.careerUrl}</p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-resume-version">Resume Version</Label>
              <Input
                id="app-resume-version"
                placeholder="e.g. Resume_2026_Backend_v3.pdf"
                value={resumeVersion}
                onChange={(e) => setResumeVersion(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="app-location">Location</Label>
              <Input
                id="app-location"
                placeholder="e.g. New York, NY / US Remote"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="app-follow-up-at">Follow-Up Reminder Date (Optional)</Label>
              <Input
                id="app-follow-up-at"
                type="date"
                value={followUpAt}
                onChange={(e) => setFollowUpAt(e.target.value)}
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <Label>Compensation Range (Optional)</Label>
              <div className="grid grid-cols-3 gap-2">
                <Input
                  aria-label="Currency"
                  placeholder="USD"
                  maxLength={8}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                />
                <Input
                  aria-label="Minimum salary"
                  type="number"
                  min={0}
                  placeholder="Min"
                  value={salaryMin}
                  onChange={(e) => setSalaryMin(e.target.value)}
                />
                <Input
                  aria-label="Maximum salary"
                  type="number"
                  min={0}
                  placeholder="Max"
                  value={salaryMax}
                  onChange={(e) => setSalaryMax(e.target.value)}
                />
              </div>
              {errors.salary ? (
                <p className="text-xs text-destructive">{errors.salary}</p>
              ) : null}
            </div>

            {statusChangedWhileEditing || !isEditing ? (
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="app-status-note">
                  {statusChangedWhileEditing ? "Status Change Note" : "Initial Status Note"}
                </Label>
                <Input
                  id="app-status-note"
                  placeholder={
                    statusChangedWhileEditing
                      ? "Why did the status change? (e.g. Passed recruiter screen)"
                      : "e.g. Applied via company careers portal"
                  }
                  value={statusNote}
                  onChange={(e) => setStatusNote(e.target.value)}
                />
              </div>
            ) : null}

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="app-notes">Personal Notes</Label>
              <Textarea
                id="app-notes"
                placeholder="Recruiter contact, interview prep topics, referral details..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose} disabled={submitting}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 className="animate-spin" />
                  Saving...
                </>
              ) : isEditing ? (
                "Save Changes"
              ) : (
                "Add Application"
              )}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
