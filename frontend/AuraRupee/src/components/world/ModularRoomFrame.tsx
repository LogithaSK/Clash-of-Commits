import { useEffect, type ReactNode } from 'react';
import { ArrowLeft } from 'lucide-react';
import type { DestinationId, ThemeId } from '../../types/aurarupee';
import { ThemeBackdrop } from './ThemeBackdrop';

interface ModularRoomFrameProps {
  destination: DestinationId;
  title: string;
  subtitle: string;
  theme: ThemeId;
  reducedMotion: boolean;
  onExitToPlaza: () => void;
  headerAction?: ReactNode;
  children: ReactNode;
}

export function ModularRoomFrame({
  destination,
  title,
  subtitle,
  theme,
  reducedMotion,
  onExitToPlaza,
  headerAction,
  children,
}: ModularRoomFrameProps) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        const activeTag = document.activeElement?.tagName;
        if (activeTag === 'INPUT' || activeTag === 'SELECT' || activeTag === 'TEXTAREA') {
          (document.activeElement as HTMLElement).blur();
          return;
        }
        onExitToPlaza();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onExitToPlaza]);

  return (
    <div
      className="relative min-h-screen w-full flex flex-col pt-20 pb-24 px-4 sm:px-8"
      data-room={destination}
    >
      <ThemeBackdrop theme={theme} reducedMotion={reducedMotion} />

      {/* Top Scrim Band so fixed HUD never collides visually with scrolled room content */}
      <div
        className="pointer-events-none fixed top-0 left-0 right-0 h-16 z-40 border-b border-[var(--border-subtle)]"
        style={{ backgroundColor: 'var(--bg-canvas)', opacity: 0.94 }}
        aria-hidden="true"
      />

      {/* Modular Architectural Room Container */}
      <div className="relative z-10 max-w-6xl w-full mx-auto rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] shadow-2xl overflow-hidden flex flex-col">
        {/* Architectural Room Skybox Strip */}
        <div className="relative px-6 py-5 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-4 min-w-0">
            <button
              type="button"
              onClick={onExitToPlaza}
              aria-label="Return to Aura Nexus Plaza"
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back to Plaza</span>
            </button>
            <div className="min-w-0">
              <h1 className="font-display text-xl sm:text-2xl font-bold text-[var(--text-primary)] leading-tight truncate">
                {title}
              </h1>
              <p className="text-xs sm:text-sm text-[var(--text-muted)] truncate">{subtitle}</p>
            </div>
          </div>

          {headerAction && <div className="flex items-center gap-2 shrink-0">{headerAction}</div>}
        </div>

        {/* Room Content */}
        <div className="p-5 sm:p-7 space-y-6">{children}</div>
      </div>
    </div>
  );
}
