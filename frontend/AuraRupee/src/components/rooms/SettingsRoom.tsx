import { useState } from 'react';
import { RotateCcw, ShieldCheck } from 'lucide-react';
import type {
  AudioSettings,
  AuraRupeeState,
  FlexiFiMode,
  ThemeId,
} from '../../types/aurarupee';
import { FLEXIFI_LABELS } from '../../engine/financeEngine';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { soundEngine } from '../../audio/soundEngine';

interface SettingsRoomProps {
  state: AuraRupeeState;
  onExitToPlaza: () => void;
  onChangeTheme: (theme: ThemeId) => void;
  onChangeFlexiFiMode: (mode: FlexiFiMode) => void;
  onToggleReducedMotion: () => void;
  onUpdateAudio: (audio: AudioSettings) => void;
  onResetDemo: () => void;
}

const THEMES: Array<{ id: ThemeId; name: string; desc: string }> = [
  {
    id: 'neon-cyberpunk',
    name: 'Neon Cyberpunk',
    desc: 'Black, purple, cyan and magenta skyline with synthwave audio.',
  },
  {
    id: 'fantasy-tech',
    name: 'Fantasy Tech',
    desc: 'Violet, gold and lavender floating islands with harmonic audio.',
  },
  {
    id: 'underground-city',
    name: 'Underground City',
    desc: 'Dark steel, teal and orange industrial labs with deep electronic audio.',
  },
];

const FLEXIFI_MODES: FlexiFiMode[] = ['lock', 'balanced', 'flex', 'hardcore'];

export function SettingsRoom({
  state,
  onExitToPlaza,
  onChangeTheme,
  onChangeFlexiFiMode,
  onToggleReducedMotion,
  onUpdateAudio,
  onResetDemo,
}: SettingsRoomProps) {
  const [confirmReset, setConfirmReset] = useState(false);

  return (
    <ModularRoomFrame
      destination="settings"
      title="Settings — World, Audio & FlexiFi Modes"
      subtitle="Configure FlexiFi reward multipliers, global themes, accessibility, and audio channels"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
    >
      {/* FlexiFi Modes */}
      <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
        <div>
          <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            FlexiFi Mode & Quest Multipliers
          </h2>
          <p className="text-xs text-[var(--text-muted)]">
            Adjusts Flex Token multipliers on qualifying quests without altering Boss HP rules.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {FLEXIFI_MODES.map((mode) => {
            const info = FLEXIFI_LABELS[mode];
            const active = state.flexiFiMode === mode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => {
                  soundEngine.playSfx('click');
                  onChangeFlexiFiMode(mode);
                }}
                className={`p-4 rounded-xl border text-left transition-colors cursor-pointer ${
                  active
                    ? 'border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)]'
                    : 'border-[var(--border-subtle)] bg-[var(--bg-canvas)] hover:border-[var(--border-strong)]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-display text-base font-semibold text-[var(--text-primary)]">
                    {info.name}
                  </span>
                  <span className="font-mono-num text-sm font-bold text-[var(--accent-primary)]">
                    ×{info.multiplier.toFixed(1)}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-[var(--text-secondary)] leading-relaxed">
                  {info.description}
                </p>
              </button>
            );
          })}
        </div>
      </section>

      {/* Global Themes */}
      <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
        <div>
          <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            Global World Theme
          </h2>
          <p className="text-xs text-[var(--text-muted)]">
            Transforms architecture, sky, particles, and soundscapes across all locations while preserving all progress.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {THEMES.map((t) => {
            const active = state.theme === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => {
                  soundEngine.playSfx('click');
                  onChangeTheme(t.id);
                }}
                className={`p-4 rounded-xl border text-left transition-colors cursor-pointer ${
                  active
                    ? 'border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)]'
                    : 'border-[var(--border-subtle)] bg-[var(--bg-canvas)] hover:border-[var(--border-strong)]'
                }`}
              >
                <div className="font-display text-base font-semibold text-[var(--text-primary)]">
                  {t.name}
                </div>
                <p className="mt-1 text-xs text-[var(--text-secondary)] leading-relaxed">
                  {t.desc}
                </p>
              </button>
            );
          })}
        </div>
      </section>

      {/* Audio Channels + Accessibility + Essential Protection */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-7 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Audio Channels
            </h2>
            <button
              type="button"
              onClick={() => onUpdateAudio({ ...state.audio, muted: !state.audio.muted })}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                state.audio.muted
                  ? 'bg-rose-500/20 text-rose-200 border border-rose-400/50'
                  : 'bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] border border-[var(--border-subtle)]'
              }`}
            >
              {state.audio.muted ? 'Global Mute: On' : 'Global Mute: Off'}
            </button>
          </div>

          <div className="space-y-3">
            {[
              { key: 'musicVolume' as const, label: 'Background Music' },
              { key: 'ambientVolume' as const, label: 'Ambient Sounds' },
              { key: 'sfxVolume' as const, label: 'Game Sound Effects' },
            ].map((ch) => (
              <div key={ch.key} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <label htmlFor={ch.key} className="text-[var(--text-secondary)]">
                    {ch.label}
                  </label>
                  <span className="font-mono-num text-[var(--text-primary)]">
                    {Math.round(state.audio[ch.key] * 100)}%
                  </span>
                </div>
                <input
                  id={ch.key}
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={state.audio[ch.key]}
                  onChange={(e) =>
                    onUpdateAudio({ ...state.audio, [ch.key]: Number(e.target.value) })
                  }
                  className="w-full accent-[var(--accent-primary)] cursor-pointer"
                />
              </div>
            ))}
          </div>
        </section>

        <section className="lg:col-span-5 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4 flex flex-col justify-between">
          <div className="space-y-4">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Accessibility & Fairness
            </h2>

            <label className="flex items-center justify-between gap-3 p-3 rounded-lg bg-[var(--bg-canvas)] border border-[var(--border-subtle)] cursor-pointer">
              <div>
                <div className="text-sm font-medium text-[var(--text-primary)]">Reduced Motion</div>
                <div className="text-xs text-[var(--text-muted)]">
                  Disables ambient particles and intense combat animations.
                </div>
              </div>
              <input
                type="checkbox"
                checked={state.reducedMotion}
                onChange={onToggleReducedMotion}
                className="w-4 h-4 accent-[var(--accent-primary)]"
              />
            </label>

            <div className="p-3 rounded-lg bg-emerald-950/20 border border-emerald-500/30 flex items-start gap-2.5">
              <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <div className="text-xs text-[var(--text-secondary)] leading-relaxed">
                Essential Protection is permanently active: Groceries & Staples, Healthcare,
                Commute & Travel, and user-marked essential expenses never trigger boss penalties.
              </div>
            </div>
          </div>

          <div className="pt-2 border-t border-[var(--border-subtle)]">
            {confirmReset ? (
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs text-rose-200">Restore initial demo data?</span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setConfirmReset(false)}
                    className="px-3 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] text-[var(--text-secondary)] cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      soundEngine.playSfx('click');
                      onResetDemo();
                      setConfirmReset(false);
                    }}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-500 text-white cursor-pointer"
                  >
                    Confirm Reset
                  </button>
                </div>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmReset(true)}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-xs font-medium border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-rose-300 hover:border-rose-400/50 cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Reset Demo Data</span>
              </button>
            )}
          </div>
        </section>
      </div>
    </ModularRoomFrame>
  );
}
