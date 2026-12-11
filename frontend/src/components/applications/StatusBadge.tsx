import type { ApplicationStatus } from "@/api/applications";
import { cn } from "@/lib/utils";

const STATUS_STYLES: Record<ApplicationStatus, string> = {
  Applied:
    "border-sky-200/80 bg-sky-50/90 text-sky-700 dark:border-sky-800/80 dark:bg-sky-950/60 dark:text-sky-300",
  Received:
    "border-cyan-200/80 bg-cyan-50/90 text-cyan-800 dark:border-cyan-800/80 dark:bg-cyan-950/60 dark:text-cyan-300",
  "Under Review":
    "border-amber-200/80 bg-amber-50/90 text-amber-800 dark:border-amber-800/80 dark:bg-amber-950/60 dark:text-amber-300",
  Shortlisted:
    "border-teal-200/80 bg-teal-50/90 text-teal-800 dark:border-teal-800/80 dark:bg-teal-950/60 dark:text-teal-300",
  Interview:
    "border-blue-200/80 bg-blue-50/90 text-blue-700 dark:border-blue-800/80 dark:bg-blue-950/60 dark:text-blue-300",
  Selected:
    "border-emerald-200/80 bg-emerald-50/90 text-emerald-700 dark:border-emerald-800/80 dark:bg-emerald-950/60 dark:text-emerald-300",
  Rejected:
    "border-rose-200/80 bg-rose-50/90 text-rose-700 dark:border-rose-800/80 dark:bg-rose-950/60 dark:text-rose-300",
  Withdrawn:
    "border-slate-200/80 bg-slate-100/90 text-slate-700 dark:border-slate-700/80 dark:bg-slate-800/70 dark:text-slate-300",
  "No Response":
    "border-zinc-200/80 bg-zinc-100/90 text-zinc-700 dark:border-zinc-700/80 dark:bg-zinc-800/70 dark:text-zinc-300",
};

export function StatusBadge({
  status,
  className,
}: {
  status: ApplicationStatus;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap backdrop-blur-xs",
        STATUS_STYLES[status],
        className,
      )}
    >
      {status}
    </span>
  );
}
