import { useEffect } from 'react';
import { motion } from 'motion/react';
import { Play } from 'lucide-react';
import type { AvatarConfig, CompanionConfig, ThemeId } from '../../types/aurarupee';
import { PlayerAvatarSvg } from '../characters/PlayerAvatarSvg';
import { CompanionSvg } from '../characters/CompanionSvg';
import { ThemeBackdrop } from './ThemeBackdrop';

interface TitleScreenProps {
  theme: ThemeId;
  onChangeTheme: (theme: ThemeId) => void;
  avatar: AvatarConfig;
  companion: CompanionConfig;
  reducedMotion: boolean;
  onStart: () => void;
}

const THEME_OPTIONS: Array<{ id: ThemeId; label: string }> = [
  { id: 'neon-cyberpunk', label: 'Neon Cyberpunk' },
  { id: 'fantasy-tech', label: 'Fantasy Tech' },
  { id: 'underground-city', label: 'Underground City' },
];

export function TitleScreen({
  theme,
  onChangeTheme,
  avatar,
  companion,
  reducedMotion,
  onStart,
}: TitleScreenProps) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        onStart();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onStart]);

  return (
    <div className="relative min-h-screen w-full flex flex-col justify-between overflow-hidden px-6 py-8 md:px-14 md:py-10">
      <ThemeBackdrop theme={theme} reducedMotion={reducedMotion} />

      {/* Top Row: Minimal World Theme Switcher */}
      <div className="relative z-10 flex items-center justify-between gap-4">
        <span className="font-display text-sm tracking-widest uppercase text-[var(--text-muted)]">
          Aura Nexus
        </span>
        <div className="flex items-center gap-2" role="group" aria-label="Select world theme">
          {THEME_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onChangeTheme(opt.id)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                theme === opt.id
                  ? 'bg-[var(--accent-primary)] text-slate-950 font-semibold'
                  : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] bg-white/5'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Focal Composition: Asymmetric Split over Negative Space */}
      <main className="relative z-10 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10 items-center my-auto py-8">
        <div className="lg:col-span-7 space-y-6">
          {/* Custom SVG Crest Emblem + Display Title */}
          <div className="flex items-center gap-3">
            <svg width="42" height="42" viewBox="0 0 42 42" aria-hidden="true">
              <polygon
                points="21,2 38,12 38,30 21,40 4,30 4,12"
                fill="none"
                stroke="var(--accent-primary)"
                strokeWidth="2"
              />
              <polygon
                points="21,9 30,21 21,33 12,21"
                fill="var(--accent-secondary)"
                opacity="0.85"
              />
            </svg>
            <span className="text-sm font-medium text-[var(--accent-primary)]">
              Personal Finance Adventure
            </span>
          </div>

          <h1 className="font-display text-5xl sm:text-6xl font-extrabold tracking-tight leading-tight text-[var(--text-primary)]">
            AuraRupee
          </h1>

          <p className="text-base sm:text-lg text-[var(--text-secondary)] max-w-xl leading-relaxed">
            Explore Aura Nexus with your Crystal Wisp companion, master everyday budgets,
            and transform Financial Shadows into lasting momentum.
          </p>

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <button
              type="button"
              data-start="true"
              onClick={onStart}
              className="inline-flex items-center gap-2.5 px-7 py-3.5 rounded-lg font-display font-semibold text-base bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 transition-transform active:scale-95 cursor-pointer shadow-lg"
            >
              <Play className="w-4 h-4 fill-current" />
              <span>Enter Aura Nexus</span>
            </button>
          </div>
        </div>

        {/* Right Spotlight: Explorer Avatar + Crystal Wisp Companion */}
        <motion.div
          className="lg:col-span-5 flex flex-col items-center justify-center p-8 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-panel)]"
          initial={reducedMotion ? undefined : { opacity: 0, y: 12 }}
          animate={reducedMotion ? undefined : { opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
        >
          <div className="flex items-end justify-center gap-4 py-4">
            <PlayerAvatarSvg
              config={avatar}
              pose="idle"
              size={156}
              reducedMotion={reducedMotion}
            />
            <div className="mb-10">
              <CompanionSvg
                config={companion}
                mood="happy"
                size={96}
                reducedMotion={reducedMotion}
              />
            </div>
          </div>
          <div className="mt-2 text-center text-sm text-[var(--text-secondary)]">
            <span className="font-semibold text-[var(--text-primary)]">{avatar.name}</span>
            <span className="mx-2 text-[var(--text-muted)]" aria-hidden="true">·</span>
            <span>Companion {companion.name}</span>
          </div>
        </motion.div>
      </main>

      {/* Bottom Clean Inline Control Hint */}
      <div className="relative z-10 text-center text-xs text-[var(--text-muted)]">
        WASD or Arrows Move · Click to Walk · E Interact · Esc Exit Room · Press Enter to Start
      </div>
    </div>
  );
}
