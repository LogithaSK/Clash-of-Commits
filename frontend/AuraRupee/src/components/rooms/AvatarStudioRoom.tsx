import { useState } from 'react';
import type {
  AuraRupeeState,
  AvatarConfig,
  AvatarPose,
  CompanionConfig,
  CompanionMood,
} from '../../types/aurarupee';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { PlayerAvatarSvg } from '../characters/PlayerAvatarSvg';
import { CompanionSvg } from '../characters/CompanionSvg';
import { soundEngine } from '../../audio/soundEngine';

interface AvatarStudioRoomProps {
  state: AuraRupeeState;
  onExitToPlaza: () => void;
  onUpdateAvatar: (avatar: AvatarConfig) => void;
  onUpdateCompanion: (companion: CompanionConfig) => void;
}

const AVATAR_POSES: AvatarPose[] = [
  'idle',
  'walking',
  'running',
  'victory',
  'surprise',
  'thinking',
  'celebration',
];

const COMPANION_MOODS: CompanionMood[] = [
  'idle',
  'moving',
  'channeling',
  'attacking',
  'happy',
  'alert',
  'thinking',
];

const COLOR_SWATCHES = ['#22d3ee', '#a855f7', '#e879f9', '#fbbf24', '#34d399', '#fb7185', '#f8fafc', '#1e293b'];
const SKIN_TONES = ['#fce0cd', '#f5d0b5', '#d9a77e', '#a97550', '#6d452c'];

export function AvatarStudioRoom({
  state,
  onExitToPlaza,
  onUpdateAvatar,
  onUpdateCompanion,
}: AvatarStudioRoomProps) {
  const [previewPose, setPreviewPose] = useState<AvatarPose>('idle');
  const [previewMood, setPreviewMood] = useState<CompanionMood>('idle');

  const isVaultItemUnlocked = (valueKey: string, defaultKeys: string[]) => {
    if (defaultKeys.includes(valueKey)) return true;
    return state.vaultItems.some((item) => item.valueKey === valueKey && item.unlocked);
  };

  return (
    <ModularRoomFrame
      destination="avatar"
      title="Avatar Studio — Explorer & Companion Customisation"
      subtitle="Customise your Explorer appearance, poses, and Crystal Wisp companion"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
    >
      {/* Live Dual Preview Stage */}
      <div className="p-6 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] flex flex-col items-center gap-5">
        <div className="flex items-end justify-center gap-8 py-4">
          <PlayerAvatarSvg
            config={state.avatar}
            pose={previewPose}
            size={168}
            reducedMotion={state.reducedMotion}
          />
          <div className="mb-10">
            <CompanionSvg
              config={state.companion}
              mood={previewMood}
              size={104}
              reducedMotion={state.reducedMotion}
            />
          </div>
        </div>

        {/* Pose & Mood Testers */}
        <div className="w-full grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-[var(--border-subtle)]">
          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-muted)]">Preview Avatar Animation</div>
            <div className="flex flex-wrap gap-1.5">
              {AVATAR_POSES.map((pose) => (
                <button
                  key={pose}
                  type="button"
                  onClick={() => {
                    soundEngine.playSfx('click');
                    setPreviewPose(pose);
                  }}
                  className={`px-2.5 py-1 rounded-md text-xs capitalize cursor-pointer ${
                    previewPose === pose
                      ? 'bg-[var(--accent-primary)] text-slate-950 font-semibold'
                      : 'bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)]'
                  }`}
                >
                  {pose}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-muted)]">Preview Companion Expression</div>
            <div className="flex flex-wrap gap-1.5">
              {COMPANION_MOODS.map((mood) => (
                <button
                  key={mood}
                  type="button"
                  onClick={() => {
                    soundEngine.playSfx('click');
                    setPreviewMood(mood);
                  }}
                  className={`px-2.5 py-1 rounded-md text-xs capitalize cursor-pointer ${
                    previewMood === mood
                      ? 'bg-[var(--accent-secondary)] text-slate-950 font-semibold'
                      : 'bg-[var(--bg-surface-elevated)] text-[var(--text-secondary)]'
                  }`}
                >
                  {mood}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Customisation Controls */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Explorer Avatar Controls */}
        <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
          <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            Explorer Avatar
          </h2>

          <div className="space-y-1.5">
            <label htmlFor="avatar-name" className="text-xs text-[var(--text-secondary)]">
              Explorer Name
            </label>
            <input
              id="avatar-name"
              type="text"
              value={state.avatar.name}
              onChange={(e) =>
                onUpdateAvatar({ ...state.avatar, name: e.target.value || 'Explorer' })
              }
              className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label htmlFor="avatar-template" className="text-xs text-[var(--text-secondary)]">
                Outfit Template
              </label>
              <select
                id="avatar-template"
                value={state.avatar.template}
                onChange={(e) =>
                  onUpdateAvatar({
                    ...state.avatar,
                    template: e.target.value as AvatarConfig['template'],
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              >
                <option value="vanguard">Vanguard</option>
                <option value="scholar">Scholar</option>
                <option value="phantom">Phantom Cloak</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="avatar-hair" className="text-xs text-[var(--text-secondary)]">
                Hair Style
              </label>
              <select
                id="avatar-hair"
                value={state.avatar.hairStyle}
                onChange={(e) =>
                  onUpdateAvatar({
                    ...state.avatar,
                    hairStyle: e.target.value as AvatarConfig['hairStyle'],
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              >
                <option value="spiky">Spiky</option>
                <option value="sleek">Sleek</option>
                <option value="bob">Bob</option>
              </select>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-secondary)]">Hair Colour</div>
            <div className="flex flex-wrap gap-2">
              {COLOR_SWATCHES.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Hair colour ${c}`}
                  onClick={() => onUpdateAvatar({ ...state.avatar, hairColor: c })}
                  className={`w-7 h-7 rounded-full border-2 cursor-pointer ${
                    state.avatar.hairColor === c ? 'border-white scale-110' : 'border-transparent'
                  }`}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-secondary)]">Outfit Colour</div>
            <div className="flex flex-wrap gap-2">
              {COLOR_SWATCHES.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Outfit colour ${c}`}
                  onClick={() => onUpdateAvatar({ ...state.avatar, outfitColor: c })}
                  className={`w-7 h-7 rounded-full border-2 cursor-pointer ${
                    state.avatar.outfitColor === c ? 'border-white scale-110' : 'border-transparent'
                  }`}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-secondary)]">Skin Tone</div>
            <div className="flex flex-wrap gap-2">
              {SKIN_TONES.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Skin tone ${c}`}
                  onClick={() => onUpdateAvatar({ ...state.avatar, skinTone: c })}
                  className={`w-7 h-7 rounded-full border-2 cursor-pointer ${
                    state.avatar.skinTone === c ? 'border-white scale-110' : 'border-transparent'
                  }`}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label htmlFor="avatar-acc" className="text-xs text-[var(--text-secondary)]">
                Accessory
              </label>
              <select
                id="avatar-acc"
                value={state.avatar.accessory}
                onChange={(e) =>
                  onUpdateAvatar({
                    ...state.avatar,
                    accessory: e.target.value as AvatarConfig['accessory'],
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              >
                <option value="none">None</option>
                <option value="headset">Aura Headset</option>
                <option value="visor" disabled={!isVaultItemUnlocked('visor', ['none', 'headset'])}>
                  Cyber Visor {isVaultItemUnlocked('visor', ['none', 'headset']) ? '' : '(Vault)'}
                </option>
                <option value="crown" disabled={!isVaultItemUnlocked('crown', ['none', 'headset'])}>
                  Astral Crown {isVaultItemUnlocked('crown', ['none', 'headset']) ? '' : '(Vault)'}
                </option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="avatar-aura" className="text-xs text-[var(--text-secondary)]">
                Aura Effect
              </label>
              <select
                id="avatar-aura"
                value={state.avatar.auraEffect}
                onChange={(e) =>
                  onUpdateAvatar({
                    ...state.avatar,
                    auraEffect: e.target.value as AvatarConfig['auraEffect'],
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              >
                <option value="none">None</option>
                <option value="pulse-ring">Pulse Ring</option>
                <option value="starlight" disabled={!isVaultItemUnlocked('starlight', ['none', 'pulse-ring'])}>
                  Starlight Orbit {isVaultItemUnlocked('starlight', ['none', 'pulse-ring']) ? '' : '(Vault)'}
                </option>
                <option value="orbit-shards" disabled={!isVaultItemUnlocked('orbit-shards', ['none', 'pulse-ring'])}>
                  Prism Shards {isVaultItemUnlocked('orbit-shards', ['none', 'pulse-ring']) ? '' : '(Vault)'}
                </option>
              </select>
            </div>
          </div>
        </section>

        {/* Crystal Wisp Companion Controls */}
        <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
          <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            Crystal Wisp Companion
          </h2>

          <div className="space-y-1.5">
            <label htmlFor="comp-name" className="text-xs text-[var(--text-secondary)]">
              Companion Name
            </label>
            <input
              id="comp-name"
              type="text"
              value={state.companion.name}
              onChange={(e) =>
                onUpdateCompanion({ ...state.companion, name: e.target.value || 'Lumi' })
              }
              className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
            />
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-secondary)]">Crystal Body Colour</div>
            <div className="flex flex-wrap gap-2">
              {COLOR_SWATCHES.slice(0, 6).map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Companion body colour ${c}`}
                  onClick={() => onUpdateCompanion({ ...state.companion, bodyColor: c })}
                  className={`w-7 h-7 rounded-full border-2 cursor-pointer ${
                    state.companion.bodyColor === c ? 'border-white scale-110' : 'border-transparent'
                  }`}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-[var(--text-secondary)]">Eye Colour</div>
            <div className="flex flex-wrap gap-2">
              {['#fef08a', '#22d3ee', '#f472b6', '#a3e635', '#ffffff'].map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Companion eye colour ${c}`}
                  onClick={() => onUpdateCompanion({ ...state.companion, eyeColor: c })}
                  className={`w-7 h-7 rounded-full border-2 cursor-pointer ${
                    state.companion.eyeColor === c ? 'border-white scale-110' : 'border-transparent'
                  }`}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label htmlFor="comp-acc" className="text-xs text-[var(--text-secondary)]">
                Companion Accessory
              </label>
              <select
                id="comp-acc"
                value={state.companion.accessory}
                onChange={(e) =>
                  onUpdateCompanion({
                    ...state.companion,
                    accessory: e.target.value as CompanionConfig['accessory'],
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              >
                <option value="none">None</option>
                <option value="ribbon">Aura Ribbon</option>
                <option value="mini-visor">Mini Visor</option>
                <option value="star-crown" disabled={!isVaultItemUnlocked('star-crown', ['none', 'ribbon', 'mini-visor'])}>
                  Star Crown {isVaultItemUnlocked('star-crown', ['none', 'ribbon', 'mini-visor']) ? '' : '(Vault)'}
                </option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="comp-aura" className="text-xs text-[var(--text-secondary)]">
                Companion Aura
              </label>
              <select
                id="comp-aura"
                value={state.companion.auraEffect}
                onChange={(e) =>
                  onUpdateCompanion({
                    ...state.companion,
                    auraEffect: e.target.value as CompanionConfig['auraEffect'],
                  })
                }
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              >
                <option value="none">None</option>
                <option value="halo">Halo Ring</option>
                <option value="sparkles">Starlight Sparkles</option>
                <option value="prism" disabled={!isVaultItemUnlocked('prism', ['none', 'halo', 'sparkles'])}>
                  Prism Resonance {isVaultItemUnlocked('prism', ['none', 'halo', 'sparkles']) ? '' : '(Vault)'}
                </option>
              </select>
            </div>
          </div>
        </section>
      </div>
    </ModularRoomFrame>
  );
}
