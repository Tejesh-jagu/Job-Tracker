import type { ReactNode } from "react";
import { ShieldCheck } from "lucide-react";

import { BrandLogo } from "@/components/ui/brand-logo";
import { ThemeToggle } from "@/components/ui/theme-toggle";

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  children: ReactNode;
}

export function AuthLayout({ title, subtitle, children }: AuthLayoutProps) {
  const appName = import.meta.env.VITE_APP_NAME || "JobTrack";

  return (
    <div className="relative flex min-h-screen items-center justify-center p-4 sm:p-6 lg:p-10">
      <div className="fixed right-4 top-4 z-20 sm:right-6 sm:top-6">
        <ThemeToggle />
      </div>

      <div className="grid w-full max-w-5xl items-center gap-6 lg:grid-cols-12 lg:gap-10">
        <div className="glass-panel hidden flex-col justify-between rounded-3xl p-9 lg:col-span-6 lg:flex lg:min-h-[520px]">
          <div className="flex items-center gap-3">
            <BrandLogo size="md" />
            <div>
              <span className="text-lg font-semibold tracking-tight">{appName}</span>
              <p className="text-xs text-muted-foreground">Personal Career Workspace</p>
            </div>
          </div>

          <div className="space-y-4">
            <h2 className="text-3xl font-semibold tracking-[-0.025em] text-foreground">
              Every application, interview, and decision in one calm surface.
            </h2>
            <p className="text-sm leading-relaxed text-muted-foreground">
              Track companies, preserve status history, review optional Gmail updates, and monitor conversion metrics without visual clutter.
            </p>
          </div>

          <div className="flex items-center gap-2 rounded-2xl border border-black/[0.06] bg-black/[0.03] px-4 py-3 text-xs text-muted-foreground dark:border-white/[0.08] dark:bg-white/[0.04]">
            <ShieldCheck className="h-4 w-4 shrink-0 text-primary" />
            <span>
              Protected with Argon2 hashing, server-side PostgreSQL sessions, and CSRF verification
            </span>
          </div>
        </div>

        <div className="w-full lg:col-span-6">
          <div className="mx-auto w-full max-w-md space-y-6">
            <div className="flex items-center justify-center gap-2.5 lg:hidden">
              <BrandLogo />
              <span className="text-xl font-semibold tracking-tight">{appName}</span>
            </div>

            <div className="space-y-1.5 text-center lg:text-left">
              <h1 className="text-2xl font-semibold tracking-[-0.02em]">{title}</h1>
              <p className="text-sm text-muted-foreground">{subtitle}</p>
            </div>
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
