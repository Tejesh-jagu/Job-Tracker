import { useState, type ReactNode } from "react";
import {
  Activity,
  Bell,
  Building2,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Mail,
  UserCheck,
} from "lucide-react";
import { NavLink } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { BrandLogo } from "@/components/ui/brand-logo";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/applications", label: "Applications", icon: ClipboardList, end: false },
  { to: "/companies", label: "Companies", icon: Building2, end: false },
  { to: "/reminders", label: "Reminders", icon: Bell, end: false },
  { to: "/gmail", label: "Gmail Sync", icon: Mail, end: false },
  { to: "/status", label: "System Status", icon: Activity, end: false },
];

export function AppShell({ children }: { children: ReactNode }) {
  const appName = import.meta.env.VITE_APP_NAME || "JobTrack";
  const { user, logout } = useAuth();
  const [signingOut, setSigningOut] = useState(false);

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await logout();
    } finally {
      setSigningOut(false);
    }
  };

  return (
    <div className="min-h-screen pb-10">
      <div className="sticky top-0 z-30 mx-auto max-w-7xl px-3 pt-3 sm:px-6 sm:pt-4">
        <header className="glass-dock rounded-2xl">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-5">
            <div className="flex items-center gap-5">
              <NavLink to="/" className="flex items-center gap-2.5">
                <BrandLogo />
                <div>
                  <span className="text-base font-semibold tracking-tight sm:text-lg">
                    {appName}
                  </span>
                  <p className="hidden text-[11px] text-muted-foreground sm:block">
                    Workspace
                  </p>
                </div>
              </NavLink>

              <nav
                className="hidden items-center gap-1 rounded-xl bg-black/[0.04] p-1 dark:bg-white/[0.06] md:flex"
                aria-label="Primary navigation"
              >
                {navItems.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    className={({ isActive }) =>
                      cn(
                        "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-all",
                        isActive
                          ? "bg-white text-foreground shadow-xs dark:bg-zinc-800 dark:text-white"
                          : "text-muted-foreground hover:text-foreground",
                      )
                    }
                  >
                    <Icon className="h-4 w-4" />
                    {label}
                  </NavLink>
                ))}
              </nav>
            </div>

            <div className="flex items-center gap-2 sm:gap-2.5">
              {user ? (
                <div className="flex items-center gap-2 text-sm">
                  <UserCheck className="h-4 w-4 text-muted-foreground" />
                  <div className="hidden text-right sm:block">
                    <p className="font-medium leading-none">{user.full_name}</p>
                    <p className="text-xs text-muted-foreground">{user.email}</p>
                  </div>
                  <Badge variant="secondary" className="sm:hidden">
                    {user.full_name}
                  </Badge>
                </div>
              ) : null}

              <ThemeToggle />

              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleSignOut()}
                disabled={signingOut}
              >
                <LogOut />
                <span className="hidden sm:inline">
                  {signingOut ? "Signing out..." : "Sign out"}
                </span>
                <span className="sr-only sm:hidden">Sign out</span>
              </Button>
            </div>
          </div>

          <nav
            className="flex items-center gap-1 overflow-x-auto border-t border-black/[0.06] px-3 py-2 dark:border-white/[0.08] md:hidden"
            aria-label="Mobile navigation"
          >
            {navItems.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all",
                    isActive
                      ? "bg-white text-foreground shadow-xs dark:bg-zinc-800 dark:text-white"
                      : "text-muted-foreground hover:text-foreground",
                  )
                }
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </NavLink>
            ))}
          </nav>
        </header>
      </div>

      <main className="mx-auto max-w-7xl px-3 pt-4 sm:px-6 sm:pt-6">
        <div className="glass-panel rounded-3xl p-4 sm:p-7">{children}</div>
      </main>
    </div>
  );
}
