import { ExternalLink, Eye, FileText, Pencil, Trash2 } from "lucide-react";

import type { JobApplication } from "@/api/applications";
import { StatusBadge } from "@/components/applications/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

interface ApplicationsTableProps {
  applications: JobApplication[];
  onView: (application: JobApplication) => void;
  onEdit: (application: JobApplication) => void;
  onDelete: (application: JobApplication) => void;
}

export function formatSalaryRange(app: JobApplication): string | null {
  if (app.salary_min === null && app.salary_max === null) return null;
  const fmt = (value: number) => value.toLocaleString();
  if (app.salary_min !== null && app.salary_max !== null) {
    return `${app.currency} ${fmt(app.salary_min)} - ${fmt(app.salary_max)}`;
  }
  if (app.salary_min !== null) {
    return `${app.currency} ${fmt(app.salary_min)}+`;
  }
  return `Up to ${app.currency} ${fmt(app.salary_max!)}`;
}

export function ApplicationsTable({
  applications,
  onView,
  onEdit,
  onDelete,
}: ApplicationsTableProps) {
  return (
    <>
      {/* Desktop responsive table */}
      <div className="glass-panel hidden overflow-hidden md:block">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-muted/40 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Applied</th>
                <th className="px-4 py-3">Resume</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {applications.map((app) => {
                const careerLink = app.career_url || app.company.careers_url;
                const salary = formatSalaryRange(app);
                return (
                  <tr
                    key={app.id}
                    className="transition-colors hover:bg-muted/30"
                  >
                    <td className="px-4 py-3.5 align-top">
                      <div className="flex items-center gap-1.5 font-medium">
                        <span>{app.company.name}</span>
                        {careerLink ? (
                          <a
                            href={careerLink}
                            target="_blank"
                            rel="noreferrer"
                            title="Open company careers page"
                            className="text-muted-foreground hover:text-primary"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        ) : null}
                      </div>
                      {app.location ? (
                        <p className="mt-0.5 text-xs text-muted-foreground">{app.location}</p>
                      ) : null}
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onView(app)}
                          className="text-left font-medium text-foreground hover:text-primary hover:underline"
                        >
                          {app.job_title}
                        </button>
                        {app.job_url ? (
                          <a
                            href={app.job_url}
                            target="_blank"
                            rel="noreferrer"
                            title="Open job description"
                            className="text-muted-foreground hover:text-primary"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        ) : null}
                      </div>
                      {salary ? (
                        <p className="mt-0.5 text-xs text-muted-foreground">{salary}</p>
                      ) : null}
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      <div className="flex flex-col gap-1">
                        <span>{app.job_type}</span>
                        <span className="text-xs text-muted-foreground">{app.work_mode}</span>
                      </div>
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      <StatusBadge status={app.status} />
                    </td>

                    <td className="px-4 py-3.5 align-top whitespace-nowrap text-muted-foreground">
                      {app.applied_at}
                    </td>

                    <td className="px-4 py-3.5 align-top">
                      {app.resume_version ? (
                        <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                          <FileText className="h-3.5 w-3.5" />
                          {app.resume_version}
                        </span>
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </td>

                    <td className="px-4 py-3.5 align-top text-right">
                      <div className="inline-flex items-center justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => onView(app)}
                          aria-label={`View ${app.job_title} at ${app.company.name}`}
                        >
                          <Eye />
                          View
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => onEdit(app)}
                          aria-label={`Edit ${app.job_title} at ${app.company.name}`}
                        >
                          <Pencil />
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => onDelete(app)}
                          className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                          aria-label={`Delete ${app.job_title} at ${app.company.name}`}
                        >
                          <Trash2 />
                          Delete
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Mobile card list */}
      <div className="space-y-3 md:hidden">
        {applications.map((app) => {
          const careerLink = app.career_url || app.company.careers_url;
          return (
            <Card key={app.id} className="p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 space-y-1">
                  <button
                    type="button"
                    onClick={() => onView(app)}
                    className="text-left font-semibold text-foreground hover:text-primary hover:underline"
                  >
                    {app.job_title}
                  </button>
                  <p className="text-sm text-muted-foreground">{app.company.name}</p>
                </div>
                <StatusBadge status={app.status} />
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <Badge variant="outline">{app.job_type}</Badge>
                <Badge variant="outline">{app.work_mode}</Badge>
                <span>Applied {app.applied_at}</span>
                {app.resume_version ? <span>Resume: {app.resume_version}</span> : null}
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t pt-3">
                <div className="flex items-center gap-3 text-xs">
                  {careerLink ? (
                    <a
                      href={careerLink}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-primary hover:underline"
                    >
                      Careers
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : null}
                  {app.job_url ? (
                    <a
                      href={app.job_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-primary hover:underline"
                    >
                      Job Post
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : null}
                </div>

                <div className="flex items-center gap-1">
                  <Button variant="ghost" size="sm" onClick={() => onView(app)}>
                    View
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => onEdit(app)}>
                    Edit
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onDelete(app)}
                    className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                  >
                    Delete
                  </Button>
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </>
  );
}

