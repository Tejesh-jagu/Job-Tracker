import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowUpDown,
  ClipboardList,
  Loader2,
  Plus,
  Search,
  X,
} from "lucide-react";

import {
  APPLICATION_STATUSES,
  JOB_TYPES,
  deleteApplication,
  listApplications,
  type ApplicationStatus,
  type JobApplication,
  type JobType,
} from "@/api/applications";
import { extractApiErrorMessage } from "@/api/client";
import { listCompanies, type Company } from "@/api/companies";
import { ApplicationDetailModal } from "@/components/applications/ApplicationDetailModal";
import { ApplicationFormModal } from "@/components/applications/ApplicationFormModal";
import { ApplicationsTable } from "@/components/applications/ApplicationsTable";
import { DeleteApplicationDialog } from "@/components/applications/DeleteApplicationDialog";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export function ApplicationsPage() {
  const [applications, setApplications] = useState<JobApplication[]>([]);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | "">("");
  const [jobTypeFilter, setJobTypeFilter] = useState<JobType | "">("");
  const [appliedFrom, setAppliedFrom] = useState("");
  const [appliedTo, setAppliedTo] = useState("");
  const [sort, setSort] = useState<"applied_desc" | "applied_asc">("applied_desc");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editingApplication, setEditingApplication] = useState<JobApplication | null>(null);
  const [detailApplicationId, setDetailApplicationId] = useState<string | null>(null);
  const [deletingApplication, setDeletingApplication] = useState<JobApplication | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const loadCompanies = useCallback(async () => {
    try {
      const data = await listCompanies();
      setCompanies(data);
    } catch {
      // Errors on initial load are surfaced by the applications request if backend is offline.
    }
  }, []);

  const loadApplications = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listApplications({
        q: search,
        status: statusFilter,
        job_type: jobTypeFilter,
        applied_from: appliedFrom || undefined,
        applied_to: appliedTo || undefined,
        sort,
        page,
        page_size: 20,
      });
      setApplications(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load job applications."));
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, jobTypeFilter, appliedFrom, appliedTo, sort, page]);

  useEffect(() => {
    void loadCompanies();
  }, [loadCompanies]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadApplications();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [loadApplications]);

  const hasActiveFilters = Boolean(
    search.trim() || statusFilter || jobTypeFilter || appliedFrom || appliedTo,
  );

  const resetFilters = () => {
    setSearch("");
    setStatusFilter("");
    setJobTypeFilter("");
    setAppliedFrom("");
    setAppliedTo("");
    setSort("applied_desc");
    setPage(1);
  };

  const handleOpenAdd = () => {
    setEditingApplication(null);
    setFormOpen(true);
  };

  const handleOpenEdit = (application: JobApplication) => {
    setEditingApplication(application);
    setFormOpen(true);
  };

  const handleSaved = async () => {
    await Promise.all([loadCompanies(), loadApplications()]);
  };

  const handleConfirmDelete = async () => {
    if (!deletingApplication) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteApplication(deletingApplication.id);
      setDeletingApplication(null);
      await loadApplications();
    } catch (err) {
      setDeleteError(extractApiErrorMessage(err, "Unable to delete application."));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Job Applications</h1>
            <p className="text-sm text-muted-foreground">
              Manage your applications, resume versions, links, and status history.
            </p>
          </div>
          <Button onClick={handleOpenAdd}>
            <Plus />
            Add Application
          </Button>
        </div>

        {/* Search, filter, and sort toolbar */}
        <Card>
          <CardContent className="pt-6">
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-6">
              <div className="lg:col-span-2">
                <Label htmlFor="filter-search" className="mb-1.5 block text-xs">
                  Search Company or Job Title
                </Label>
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                  <Input
                    id="filter-search"
                    placeholder="Search company or role..."
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setPage(1);
                    }}
                    className="pl-9"
                  />
                </div>
              </div>

              <div>
                <Label htmlFor="filter-status" className="mb-1.5 block text-xs">
                  Status
                </Label>
                <Select
                  id="filter-status"
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value as ApplicationStatus | "");
                    setPage(1);
                  }}
                >
                  <option value="">All Statuses</option>
                  {APPLICATION_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <Label htmlFor="filter-job-type" className="mb-1.5 block text-xs">
                  Job Type
                </Label>
                <Select
                  id="filter-job-type"
                  value={jobTypeFilter}
                  onChange={(e) => {
                    setJobTypeFilter(e.target.value as JobType | "");
                    setPage(1);
                  }}
                >
                  <option value="">All Job Types</option>
                  {JOB_TYPES.map((jt) => (
                    <option key={jt} value={jt}>
                      {jt}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <Label htmlFor="filter-applied-from" className="mb-1.5 block text-xs">
                  Applied From
                </Label>
                <Input
                  id="filter-applied-from"
                  type="date"
                  value={appliedFrom}
                  onChange={(e) => {
                    setAppliedFrom(e.target.value);
                    setPage(1);
                  }}
                />
              </div>

              <div>
                <Label htmlFor="filter-applied-to" className="mb-1.5 block text-xs">
                  Applied To
                </Label>
                <Input
                  id="filter-applied-to"
                  type="date"
                  value={appliedTo}
                  onChange={(e) => {
                    setAppliedTo(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t pt-4 text-sm">
              <div className="flex items-center gap-3">
                <span className="text-muted-foreground">
                  {total} {total === 1 ? "application" : "applications"}
                </span>
                {hasActiveFilters ? (
                  <Button variant="ghost" size="sm" onClick={resetFilters}>
                    <X />
                    Clear filters
                  </Button>
                ) : null}
              </div>

              <div className="flex items-center gap-2">
                <ArrowUpDown className="h-4 w-4 text-muted-foreground" />
                <Label htmlFor="sort-applications" className="text-xs text-muted-foreground">
                  Sort by applied date:
                </Label>
                <Select
                  id="sort-applications"
                  className="w-44"
                  value={sort}
                  onChange={(e) => {
                    setSort(e.target.value as "applied_desc" | "applied_asc");
                    setPage(1);
                  }}
                >
                  <option value="applied_desc">Newest first</option>
                  <option value="applied_asc">Oldest first</option>
                </Select>
              </div>
            </div>
          </CardContent>
        </Card>

        {error ? (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        ) : null}

        {loading ? (
          <Card className="p-12">
            <div className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Loading applications...</span>
            </div>
          </Card>
        ) : applications.length === 0 ? (
          <Card className="p-12 text-center">
            <div className="mx-auto flex max-w-md flex-col items-center space-y-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-muted text-muted-foreground">
                <ClipboardList className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-semibold">
                {hasActiveFilters ? "No matching applications" : "No applications yet"}
              </h2>
              <p className="text-sm text-muted-foreground">
                {hasActiveFilters
                  ? "Try clearing or adjusting your search, status, date, or job type filters."
                  : "Add your first job application to track statuses, resume versions, and notes."}
              </p>
              {hasActiveFilters ? (
                <Button variant="outline" onClick={resetFilters}>
                  Clear filters
                </Button>
              ) : (
                <Button onClick={handleOpenAdd}>
                  <Plus />
                  Add Application
                </Button>
              )}
            </div>
          </Card>
        ) : (
          <>
            <ApplicationsTable
              applications={applications}
              onView={(app) => setDetailApplicationId(app.id)}
              onEdit={handleOpenEdit}
              onDelete={(app) => {
                setDeleteError(null);
                setDeletingApplication(app);
              }}
            />

            {totalPages > 1 ? (
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">
                  Page {page} of {totalPages}
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={page <= 1}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    disabled={page >= totalPages}
                  >
                    Next
                  </Button>
                </div>
              </div>
            ) : null}
          </>
        )}
      </div>

      <ApplicationFormModal
        open={formOpen}
        application={editingApplication}
        companies={companies}
        onClose={() => setFormOpen(false)}
        onSaved={handleSaved}
      />

      <ApplicationDetailModal
        applicationId={detailApplicationId}
        onClose={() => setDetailApplicationId(null)}
        onEdit={handleOpenEdit}
        onUpdated={() => {
          void loadApplications();
        }}
      />

      <DeleteApplicationDialog
        application={deletingApplication}
        deleting={deleting}
        error={deleteError}
        onCancel={() => setDeletingApplication(null)}
        onConfirm={handleConfirmDelete}
      />
    </AppShell>
  );
}

