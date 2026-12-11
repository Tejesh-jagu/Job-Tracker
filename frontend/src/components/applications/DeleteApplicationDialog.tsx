import { AlertTriangle, Loader2 } from "lucide-react";

import type { JobApplication } from "@/api/applications";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

interface DeleteApplicationDialogProps {
  application: JobApplication | null;
  deleting: boolean;
  error: string | null;
  onCancel: () => void;
  onConfirm: () => Promise<void>;
}

export function DeleteApplicationDialog({
  application,
  deleting,
  error,
  onCancel,
  onConfirm,
}: DeleteApplicationDialogProps) {
  return (
    <Dialog open={application !== null} onOpenChange={(open) => !open && onCancel()}>
      <DialogContent className="max-w-md" onClose={onCancel}>
        <DialogHeader>
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <DialogTitle>Delete job application?</DialogTitle>
          <DialogDescription>
            {application
              ? `This will permanently delete your application for "${application.job_title}" at "${application.company.name}" along with its status history.`
              : ""}
          </DialogDescription>
        </DialogHeader>

        {error ? (
          <p className="rounded-md bg-destructive/10 px-3 py-2 text-xs text-destructive">
            {error}
          </p>
        ) : null}

        <DialogFooter>
          <Button variant="outline" onClick={onCancel} disabled={deleting}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            onClick={() => void onConfirm()}
            disabled={deleting}
          >
            {deleting ? (
              <>
                <Loader2 className="animate-spin" />
                Deleting...
              </>
            ) : (
              "Confirm Delete"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

