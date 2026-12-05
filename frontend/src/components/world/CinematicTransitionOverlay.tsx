import { AnimatePresence, motion } from 'motion/react';
import type { DestinationId, ThemeId } from '../../types/aurarupee';

export interface CinematicPulse {
  key: number;
  kind: 'arrival' | 'portal' | 'theme';
  label: string;
  sublabel?: string;
}

interface CinematicTransitionOverlayProps {
  pulse: CinematicPulse | null;
  theme: ThemeId;
  reducedMotion: boolean;
}

export const DESTINATION_TITLES: Record<DestinationId, string> = {
  plaza: 'Aura Nexus Plaza',
  dashboard: 'Nexus Plaza Overview',
  battle: 'Battle District',
  economy: 'Economy Terminal',
  archive: 'Mind Archive',
  simulator: 'Future Simulator',
  vault: 'Achievement Vault',
  avatar: 'Avatar Studio',
  settings: 'Nexus Settings',
};

export function CinematicTransitionOverlay({
  pulse,
  theme,
  reducedMotion,
}: CinematicTransitionOverlayProps) {
  if (reducedMotion) return null;

  const ringColor =
    theme === 'fantasy-tech'
      ? '#fbbf24'
      : theme === 'underground-city'
        ? '#2dd4bf'
        : '#22d3ee';

  const secondaryColor =
    theme === 'fantasy-tech'
      ? '#818cf8'
      : theme === 'underground-city'
        ? '#fb923c'
        : '#e879f9';

  return (
    <AnimatePresence>
      {pulse && (
        <motion.div
          key={pulse.key}
          className="pointer-events-none fixed inset-0 z-[60] flex items-center justify-center overflow-hidden"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.22 }}
          aria-hidden="true"
        >
          {/* Radial Thematic Energy Sweep */}
          <motion.div
            className="absolute inset-0"
            style={{
              background:
                pulse.kind === 'theme'
                  ? `radial-gradient(circle at 50% 50%, ${ringColor}33 0%, ${secondaryColor}22 40%, transparent 72%)`
                  : `radial-gradient(circle at 50% 50%, ${ringColor}28 0%, rgba(5,4,14,0.68) 60%, rgba(5,4,14,0.88) 100%)`,
            }}
            initial={{ opacity: 0 }}
            animate={{ opacity: [0, 1, 0] }}
            transition={{ duration: pulse.kind === 'arrival' ? 0.95 : 0.55, ease: 'easeOut' }}
          />

          {/* Expanding Concentric Portal Rings */}
          <motion.svg
            viewBox="0 0 240 240"
            className="w-72 h-72 overflow-visible"
            initial={{ scale: 0.5, opacity: 0.95, rotate: -18 }}
            animate={{ scale: pulse.kind === 'arrival' ? 2.4 : 1.85, opacity: 0, rotate: 24 }}
            transition={{ duration: pulse.kind === 'arrival' ? 0.9 : 0.52, ease: [0.16, 1, 0.3, 1] }}
          >
            <circle
              cx="120"
              cy="120"
              r="88"
              fill="none"
              stroke={ringColor}
              strokeWidth="2.5"
              strokeDasharray="16 10"
            />
            <circle
              cx="120"
              cy="120"
              r="62"
              fill="none"
              stroke={secondaryColor}
              strokeWidth="1.8"
            />
            <polygon
              points="120,24 204,120 120,216 36,120"
              fill="none"
              stroke={ringColor}
              strokeWidth="1.2"
              opacity="0.7"
            />
          </motion.svg>

          {/* Crisp Floating Zone / Theme Banner */}
          <motion.div
            className="absolute flex flex-col items-center text-center px-6"
            initial={{ opacity: 0, y: 10, scale: 0.95 }}
            animate={{ opacity: [0, 1, 1, 0], y: [10, 0, 0, -8], scale: 1 }}
            transition={{ duration: pulse.kind === 'arrival' ? 0.9 : 0.52, times: [0, 0.2, 0.72, 1] }}
          >
            <div className="font-display text-2xl sm:text-3xl font-bold tracking-wide text-white drop-shadow-lg">
              {pulse.label}
            </div>
            {pulse.sublabel && (
              <div className="mt-1 text-xs tracking-wider uppercase text-slate-200/90">
                {pulse.sublabel}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
