import { cn } from "@/lib/utils";

interface BrandLogoProps {
  className?: string;
  size?: "sm" | "md" | "lg";
}

export function BrandLogo({ className, size = "md" }: BrandLogoProps) {
  const dimensions =
    size === "sm" ? "h-8 w-8" : size === "lg" ? "h-11 w-11" : "h-9 w-9";

  return (
    <div
      className={cn(
        "relative flex shrink-0 items-center justify-center rounded-[11px] border border-black/10 bg-zinc-900 text-white shadow-[0_4px_12px_rgba(0,0,0,0.14),inset_0_1px_0_rgba(255,255,255,0.22)] dark:border-white/15 dark:bg-white dark:text-zinc-950 dark:shadow-[0_4px_14px_rgba(0,0,0,0.4),inset_0_1px_0_rgba(255,255,255,0.6)]",
        dimensions,
        className,
      )}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        className="h-5 w-5"
        xmlns="http://www.w3.org/2000/svg"
      >
        <rect
          x="3.5"
          y="4.5"
          width="17"
          height="15"
          rx="4"
          stroke="currentColor"
          strokeWidth="1.75"
        />
        <path
          d="M8 12.25L10.75 15L16.25 9.25"
          stroke="currentColor"
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
}
