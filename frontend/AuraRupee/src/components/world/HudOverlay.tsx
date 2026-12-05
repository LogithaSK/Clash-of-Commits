import { useState } from 'react';
import {
  BookOpen,
  Compass,
  LayoutDashboard,
  Palette,
  Settings,
  Sparkles,
  Swords,
  Trophy,
  User,
  Volume2,
  VolumeX,
  Wallet,
  X,
} from 'lucide-react';
import type {
  AvatarConfig,
  DestinationId,
  ExplorerTier,
  FlexiFiMode,
  ThemeId,
} from '../../types/aurarupee';
import { FLEXIFI_LABELS } from '../../engine/financeEngine';
import { STORY_CHAPTERS } from '../../data/seedData';
import { soundEngine } from '../../audio/soundEngine';

interface HudOverlayProps {
  currentDestination: DestinationId;
  avatar: AvatarConfig;
  flexTokens: number;
  tier: ExplorerTier;
  flexiFiMode: FlexiFiMode;
  theme: ThemeId;
  muted: boolean;
  pacifiedBossCount: number;
  onNavigate: (dest: DestinationId) => void;
  onCycleTheme: () => void;
  onToggleMute: () => void;
}

const NAV_ITEMS: Array<{
  id: DestinationId;
  label: string;
  icon: typeof Compass;
}> = [
  { id: 'plaza', label: 'Plaza', icon: Compass },
  { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
  { id: 'battle', label: 'Battle', icon: Swords },
  { id: 'economy', label: 'Economy', icon: Wallet },
  { id: 'archive', label: 'DNA', icon: Sparkles },
  { id: 'simulator', label: 'Simulator', icon: BookOpen },
  { id: 'vault', label: 'Vault', icon: Trophy },
  { id: 'avatar', label: 'Studio', icon: User },
];

const THEME_LABELS: Record<ThemeId, string> = {
  'neon-cyberpunk': 'Neon Cyberpunk',
  'fantasy-tech': 'Fantasy Tech',
  'underground-city': 'Underground City',
};

export function HudOverlay({
  currentDestination,
  avatar,
  flexTokens,
  tier,
  flexiFiMode,
  theme,
  muted,
  pacifiedBossCount,
  onNavigate,
  onCycleTheme,
  onToggleMute,
}: HudOverlayProps) {
  const [storyOpen, setStoryOpen] = useState(false);

  const modeInfo = FLEXIFI_LABELS[flexiFiMode];

  return (
    <>
      {/* Top Perimeter HUD (Pointer-Events Pass-Through Wrapper) */}
      <div className="pointer-events-none fixed top-0 left-0 right-0 z-50 flex items-center justify-between gap-3 px-4 py-3">
        {/* Top-Left: Explorer Identity & Flex Token Status */}
        <div className="pointer-events-auto flex items-center gap-3 px-3.5 py-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] shadow-lg">
          <div className="flex flex-col">
            <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)] whitespace-nowrap">
              <span className="font-display text-sm">{avatar.name}</span>
              <span className="text-[var(--text-muted)]" aria-hidden="true">·</span>
              <span className="text-[var(--accent-primary)]">{tier}</span>
              <span className="text-[var(--text-muted)]" aria-hidden="true">·</span>
              <span className="font-mono-num text-[var(--accent-secondary)]">
                {flexTokens.toLocaleString('en-IN')} FT
              </span>
            </div>
            <div className="text-[11px] text-[var(--text-muted)] whitespace-nowrap">
              {modeInfo.name} Mode (×{modeInfo.multiplier.toFixed(1)})
            </div>
          </div>
        </div>

        {/* Top-Right: Theme, Story Codex, Audio Mute, Settings */}
        <div className="pointer-events-auto flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              soundEngine.playSfx('click');
              onCycleTheme();
            }}
            aria-label={`Switch world theme (current: ${THEME_LABELS[theme]})`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent-primary)] transition-colors cursor-pointer whitespace-nowrap"
          >
            <Palette className="w-3.5 h-3.5 text-[var(--accent-primary)]" />
            <span className="hidden sm:inline">{THEME_LABELS[theme]}</span>
          </button>

          <button
            type="button"
            onClick={() => {
              soundEngine.playSfx('click');
              setStoryOpen(true);
            }}
            aria-label="Open Story Codex"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent-primary)] transition-colors cursor-pointer whitespace-nowrap"
          >
            <BookOpen className="w-3.5 h-3.5 text-[var(--accent-secondary)]" />
            <span className="hidden sm:inline">Story</span>
          </button>

          <button
            type="button"
            onClick={onToggleMute}
            aria-label={muted ? 'Unmute audio' : 'Mute audio'}
            className="p-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] transition-colors cursor-pointer"
          >
            {muted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4 text-[var(--accent-primary)]" />}
          </button>

          <button
            type="button"
            onClick={() => {
              soundEngine.playSfx('click');
              onNavigate('settings');
            }}
            aria-label="Open Settings"
            className={`p-2 rounded-xl border bg-[var(--bg-panel)] text-[var(--text-primary)] transition-colors cursor-pointer ${
              currentDestination === 'settings'
                ? 'border-[var(--accent-primary)] text-[var(--accent-primary)]'
                : 'border-[var(--border-subtle)] hover:border-[var(--accent-primary)]'
            }`}
          >
            <Settings className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Bottom Quick-Travel Navigation Dock */}
      <nav
        aria-label="Aura Nexus quick travel"
        className="pointer-events-none fixed bottom-3 left-0 right-0 z-50 flex justify-center px-3"
      >
        <div className="pointer-events-auto flex items-center gap-1 p-1.5 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-panel)] shadow-2xl overflow-x-auto max-w-full">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = currentDestination === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  soundEngine.playSfx(item.id === 'plaza' ? 'exit' : 'enter');
                  onNavigate(item.id);
                }}
                aria-current={active ? 'page' : undefined}
                className={`inline-flex items-center gap-1 sm:gap-1.5 px-2.5 sm:px-3 py-1.5 sm:py-2 rounded-xl text-[11px] sm:text-xs font-medium transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
                  active
                    ? 'bg-[var(--accent-primary)] text-slate-950 font-semibold'
                    : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-white/5'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      {/* Optional Light Narrative Story Codex Drawer */}
      {storyOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/65 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="The Awakening of Aura Nexus — Story Codex"
        >
          <div className="max-w-xl w-full rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] p-6 shadow-2xl space-y-5">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">
                  The Awakening of Aura Nexus
                </h2>
                <p className="text-xs text-[var(--text-muted)] mt-1">
                  Optional chronicle · Financial tools remain open at all times
                </p>
              </div>
              <button
                type="button"
                onClick={() => setStoryOpen(false)}
                aria-label="Close Story Codex"
                className="p-2 rounded-lg border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-4">
              {STORY_CHAPTERS.map((ch) => {
                const unlocked =
                  ch.unlockedByDefault || pacifiedBossCount >= ch.requiredPacifiedBosses;
                return (
                  <div
                    key={ch.id}
                    className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] space-y-1.5"
                  >
                    <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                      <span>{ch.numberLabel}</span>
                      <span>
                        {unlocked
                          ? 'Unlocked'
                          : `Pacify ${ch.requiredPacifiedBosses} Shadows to unlock (${pacifiedBossCount}/${ch.requiredPacifiedBosses})`}
                      </span>
                    </div>
                    <h3 className="font-display text-base font-semibold text-[var(--text-primary)]">
                      {ch.title}
                    </h3>
                    <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                      {unlocked
                        ? ch.summary
                        : 'Continue balancing budgets and pacifying Financial Shadows in the Battle District to reveal this chapter.'}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
