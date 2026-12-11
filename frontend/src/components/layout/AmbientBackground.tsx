import { useEffect, useRef } from "react";

/**
 * Full-viewport blurred ambient aurora video backdrop shared across auth and workspace routes.
 */
export function AmbientBackground() {
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || typeof window.matchMedia !== "function") {
      return;
    }

    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    let pausedByPreference = false;

    const syncPlayback = () => {
      if (mediaQuery.matches) {
        if (!video.paused && typeof video.pause === "function") {
          video.pause();
          pausedByPreference = true;
        }
      } else if (pausedByPreference && typeof video.play === "function") {
        pausedByPreference = false;
        const playResult = video.play() as Promise<void> | undefined;
        playResult?.catch?.(() => {
          // Browsers may block autoplay until interaction in restricted environments.
        });
      }
    };

    syncPlayback();
    mediaQuery.addEventListener("change", syncPlayback);
    return () => mediaQuery.removeEventListener("change", syncPlayback);
  }, []);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden select-none bg-[#eaf0f6] dark:bg-[#070b12]"
    >
      <video
        ref={videoRef}
        data-testid="ambient-background-video"
        src="/bg-aurora.mp4"
        autoPlay
        loop
        muted
        playsInline
        preload="auto"
        disablePictureInPicture
        className="h-full w-full scale-105 transform-gpu object-cover opacity-90 blur-[6px] saturate-115 brightness-105 sm:blur-[8px] dark:opacity-85 dark:brightness-95"
      />

      {/* Light atmospheric veil keeps the aurora clearly visible without double-blurring */}
      <div className="absolute inset-0 bg-gradient-to-b from-white/52 via-white/40 to-[#edf3f8]/55 dark:from-[#070b12]/35 dark:via-[#070b12]/22 dark:to-[#05080d]/42" />

      {/* Soft studio sheen to harmonize with floating glass surfaces */}
      <div
        className="absolute inset-0 opacity-65 dark:opacity-40"
        style={{
          backgroundImage:
            "radial-gradient(1000px 520px at 18% 0%, rgba(255,255,255,0.45), transparent 65%), radial-gradient(820px 480px at 85% 92%, rgba(186,230,253,0.18), transparent 62%)",
        }}
      />
    </div>
  );
}
