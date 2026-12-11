import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Building2,
  ExternalLink,
  Loader2,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";

import { extractApiErrorMessage } from "@/api/client";
import {
  createCompany,
  deleteCompany,
  listCompanies,
  updateCompany,
  type Company,
} from "@/api/companies";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
import { Textarea } from "@/components/ui/textarea";

function isValidHttpUrl(value: string): boolean {
  if (!value.trim()) return true;
  return value.trim().startsWith("http://") || value.trim().startsWith("https://");
}

export function CompaniesPage() {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editingCompany, setEditingCompany] = useState<Company | null>(null);
  const [name, setName] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [careersUrl, setCareersUrl] = useState("");
  const [location, setLocation] = useState("");
  const [industry, setIndustry] = useState("");
  const [notes, setNotes] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [deletingCompany, setDeletingCompany] = useState<Company | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const loadCompanies = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listCompanies(search);
      setCompanies(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load companies."));
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadCompanies();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [loadCompanies]);

  const openAddModal = () => {
    setEditingCompany(null);
    setName("");
    setWebsiteUrl("");
    setCareersUrl("");
    setLocation("");
    setIndustry("");
    setNotes("");
    setFormError(null);
    setFormOpen(true);
  };

  const openEditModal = (company: Company) => {
    setEditingCompany(company);
    setName(company.name);
    setWebsiteUrl(company.website_url ?? "");
    setCareersUrl(company.careers_url ?? "");
    setLocation(company.location ?? "");
    setIndustry(company.industry ?? "");
    setNotes(company.notes ?? "");
    setFormError(null);
    setFormOpen(true);
  };

  const handleSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);

    if (!name.trim()) {
      setFormError("Company name is required.");
      return;
    }
    if (!isValidHttpUrl(websiteUrl) || !isValidHttpUrl(careersUrl)) {
      setFormError("URLs must start with http:// or https://.");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        name: name.trim(),
        website_url: websiteUrl.trim() || null,
        careers_url: careersUrl.trim() || null,
        location: location.trim() || null,
        industry: industry.trim() || null,
        notes: notes.trim() || null,
      };
      if (editingCompany) {
        await updateCompany(editingCompany.id, payload);
      } else {
        await createCompany(payload);
      }
      setFormOpen(false);
      await loadCompanies();
    } catch (err) {
      setFormError(extractApiErrorMessage(err, "Unable to save company."));
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingCompany) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteCompany(deletingCompany.id);
      setDeletingCompany(null);
      await loadCompanies();
    } catch (err) {
      setDeleteError(extractApiErrorMessage(err, "Unable to delete company."));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Companies</h1>
            <p className="text-sm text-muted-foreground">
              Save company profiles, career pages, and notes for your job search.
            </p>
          </div>
          <Button onClick={openAddModal}>
            <Plus />
            Add Company
          </Button>
        </div>

        <div className="relative max-w-md">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            aria-label="Search companies"
            placeholder="Search companies by name..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>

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
              <span>Loading companies...</span>
            </div>
          </Card>
        ) : companies.length === 0 ? (
          <Card className="p-12 text-center">
            <div className="mx-auto flex max-w-md flex-col items-center space-y-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
                <Building2 className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-semibold">No companies yet</h2>
              <p className="text-sm text-muted-foreground">
                Add company records with their career URLs and notes, or create them directly while adding an application.
              </p>
              <Button onClick={openAddModal}>
                <Plus />
                Add Company
              </Button>
            </div>
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {companies.map((company) => (
              <Card key={company.id} className="flex flex-col justify-between">
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-base">{company.name}</CardTitle>
                      {company.industry || company.location ? (
                        <p className="mt-1 text-xs text-muted-foreground">
                          {[company.industry, company.location].filter(Boolean).join(" • ")}
                        </p>
                      ) : null}
                    </div>
                    <div className="flex items-center gap-1">
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => openEditModal(company)}
                        aria-label={`Edit ${company.name}`}
                      >
                        <Pencil className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => {
                          setDeleteError(null);
                          setDeletingCompany(company);
                        }}
                        className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                        aria-label={`Delete ${company.name}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                </CardHeader>

                <CardContent className="space-y-3 text-sm">
                  <div className="flex flex-wrap gap-3 text-xs">
                    {company.careers_url ? (
                      <a
                        href={company.careers_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                      >
                        Careers Page
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                    {company.website_url ? (
                      <a
                        href={company.website_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground hover:underline"
                      >
                        Website
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                  </div>
                  {company.notes ? (
                    <p className="line-clamp-3 text-xs text-muted-foreground">{company.notes}</p>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Add / Edit Company Dialog */}
      <Dialog open={formOpen} onOpenChange={(open) => !open && setFormOpen(false)}>
        <DialogContent className="max-w-lg" onClose={() => setFormOpen(false)}>
          <DialogHeader>
            <DialogTitle>{editingCompany ? "Edit Company" : "Add Company"}</DialogTitle>
            <DialogDescription>
              Store company details and direct links to their careers portal.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSave} noValidate className="space-y-4">
            {formError ? (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{formError}</span>
              </Alert>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="company-name">Company Name *</Label>
              <Input
                id="company-name"
                placeholder="e.g. Stripe"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="company-careers-url">Careers URL</Label>
              <Input
                id="company-careers-url"
                type="url"
                placeholder="https://stripe.com/jobs"
                value={careersUrl}
                onChange={(e) => setCareersUrl(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="company-website-url">Website URL</Label>
              <Input
                id="company-website-url"
                type="url"
                placeholder="https://stripe.com"
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="company-industry">Industry</Label>
                <Input
                  id="company-industry"
                  placeholder="e.g. Fintech"
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="company-location">Headquarters / Location</Label>
                <Input
                  id="company-location"
                  placeholder="e.g. San Francisco, CA"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="company-notes">Notes</Label>
              <Textarea
                id="company-notes"
                placeholder="Company culture, interview process notes..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setFormOpen(false)}
                disabled={saving}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? (
                  <>
                    <Loader2 className="animate-spin" />
                    Saving...
                  </>
                ) : editingCompany ? (
                  "Save Changes"
                ) : (
                  "Create Company"
                )}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Delete Company Confirmation Dialog */}
      <Dialog open={deletingCompany !== null} onOpenChange={(open) => !open && setDeletingCompany(null)}>
        <DialogContent className="max-w-md" onClose={() => setDeletingCompany(null)}>
          <DialogHeader>
            <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
              <AlertTriangle className="h-5 w-5" />
            </div>
            <DialogTitle>Delete company?</DialogTitle>
            <DialogDescription>
              {deletingCompany
                ? `Deleting "${deletingCompany.name}" will also delete all job applications linked to this company.`
                : ""}
            </DialogDescription>
          </DialogHeader>

          {deleteError ? (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-xs text-destructive">
              {deleteError}
            </p>
          ) : null}

          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setDeletingCompany(null)}
              disabled={deleting}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => void handleConfirmDelete()}
              disabled={deleting}
            >
              {deleting ? <Loader2 className="animate-spin" /> : "Confirm Delete"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}

