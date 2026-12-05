import { useEffect, useRef, useState } from 'react';
import { motion } from 'motion/react';
import { Check, Lock, Sparkles, Swords, Trophy } from 'lucide-react';
import type {
  AuraRupeeState,
  AvatarPose,
  BossId,
  CompanionAbility,
  CompanionMood,
  DestinationId,
} from '../../types/aurarupee';
import {
  calculateQuestTokenReward,
  canAcceptBossMission,
  evaluateRuleProgress,
  getEffectiveMissionStatus,
  getEffectiveSideQuestStatus,
  isMissionUnlocked,
} from '../../engine/financeEngine';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { PlayerAvatarSvg } from '../characters/PlayerAvatarSvg';
import { CompanionSvg } from '../characters/CompanionSvg';
import { BossSvg, type BossAnimState as BossAnim } from '../characters/BossSvg';
import { soundEngine } from '../../audio/soundEngine';

interface BattleArenaRoomProps {
  state: AuraRupeeState;
  selectedBossId: BossId;
  onSelectBoss: (bossId: BossId) => void;
  onExitToPlaza: () => void;
  onNavigate: (dest: DestinationId) => void;
  onAcceptBossMission: (bossId: BossId, missionId: string) => void;
  onAbandonBossMission: (bossId: BossId, missionId: string) => void;
  onClaimBossMission: (bossId: BossId, missionId: string) => void;
  onAcceptSideQuest: (questId: string) => void;
  onAbandonSideQuest: (questId: string) => void;
  onClaimSideQuest: (questId: string) => void;
}

const ARENA_THEMES: Record<
  BossId,
  {
    bgGradient: string;
    borderAccent: string;
    abilityAccent: string;
    environmentLabel: string;
  }
> = {
  'hunger-monster': {
    bgGradient: 'radial-gradient(circle at 75% 45%, rgba(251, 146, 60, 0.25), rgba(124, 45, 18, 0.14) 55%, rgba(9, 7, 16, 0.92))',
    borderAccent: 'rgba(251, 146, 60, 0.5)',
    abilityAccent: '#fb923c',
    environmentLabel: 'Scorched Ember Kitchen Arena',
  },
  'shopping-goblin': {
    bgGradient: 'radial-gradient(circle at 75% 45%, rgba(163, 230, 53, 0.22), rgba(20, 83, 45, 0.14) 55%, rgba(9, 7, 16, 0.92))',
    borderAccent: 'rgba(163, 230, 53, 0.5)',
    abilityAccent: '#a3e635',
    environmentLabel: 'Neon Bazaar Vault Arena',
  },
  'impulse-phantom': {
    bgGradient: 'radial-gradient(circle at 75% 45%, rgba(34, 211, 238, 0.24), rgba(30, 58, 138, 0.14) 55%, rgba(9, 7, 16, 0.92))',
    borderAccent: 'rgba(34, 211, 238, 0.5)',
    abilityAccent: '#22d3ee',
    environmentLabel: 'Phase-Shift Surge Arena',
  },
  'patience-phantom': {
    bgGradient: 'radial-gradient(circle at 75% 45%, rgba(232, 121, 249, 0.24), rgba(88, 28, 135, 0.16) 55%, rgba(9, 7, 16, 0.92))',
    borderAccent: 'rgba(232, 121, 249, 0.5)',
    abilityAccent: '#e879f9',
    environmentLabel: 'Chronos Pendulum Arena',
  },
};

const ABILITY_INFO: Array<{
  name: CompanionAbility;
  role: string;
}> = [
  { name: 'Aura Blast', role: 'Primary Boss Finisher' },
  { name: 'Insight Wave', role: 'Audit & Analysis Strike' },
  { name: 'Time Pulse', role: 'Simulator & Wait Strike' },
  { name: 'Guardian Shield', role: 'Budget & Essential Strike' },
];

export function BattleArenaRoom({
  state,
  selectedBossId,
  onSelectBoss,
  onExitToPlaza,
  onNavigate,
  onAcceptBossMission,
  onAbandonBossMission,
  onClaimBossMission,
  onAcceptSideQuest,
  onAbandonSideQuest,
  onClaimSideQuest,
}: BattleArenaRoomProps) {
  const [activeTab, setActiveTab] = useState<'boss' | 'quests'>('boss');
  const [attackPhase, setAttackPhase] = useState<
    'idle' | 'charging' | 'firing' | 'impact' | 'celebrating'
  >('idle');
  const [activeAbility, setActiveAbility] = useState<CompanionAbility>('Aura Blast');
  const [arenaBanner, setArenaBanner] = useState<string | null>(null);
  const [lastDamageText, setLastDamageText] = useState<string | null>(null);
  const [encounterFlare, setEncounterFlare] = useState<boolean>(true);
  const flareTimerRef = useRef<number | null>(null);

  useEffect(() => {
    flareTimerRef.current = window.setTimeout(() => {
      setEncounterFlare(false);
    }, 750);
    return () => {
      if (flareTimerRef.current) window.clearTimeout(flareTimerRef.current);
    };
  }, []);

  const handleBossTabSelect = (bossId: BossId) => {
    if (bossId === selectedBossId) return;
    onSelectBoss(bossId);
    soundEngine.playSfx('encounter');
    setEncounterFlare(true);
    if (flareTimerRef.current) window.clearTimeout(flareTimerRef.current);
    flareTimerRef.current = window.setTimeout(() => {
      setEncounterFlare(false);
    }, 750);
  };

  const boss = state.bosses.find((b) => b.id === selectedBossId) ?? state.bosses[0];
  const arenaStyle = ARENA_THEMES[boss.id];

  const evalCtx = {
    transactions: state.transactions,
    budgets: state.budgets,
    watchlist: state.watchlist,
  };

  const bossSize =
    boss.sizeLabel === 'Giant'
      ? 195
      : boss.sizeLabel === 'Tall'
        ? 175
        : boss.sizeLabel === 'Medium'
          ? 160
          : 132;

  const avatarPose: AvatarPose =
    attackPhase === 'celebrating'
      ? 'victory'
      : attackPhase === 'charging'
        ? 'thinking'
        : 'idle';

  const companionMood: CompanionMood =
    attackPhase === 'charging'
      ? 'channeling'
      : attackPhase === 'firing'
        ? 'attacking'
        : attackPhase === 'celebrating'
          ? 'happy'
          : 'idle';

  const bossAnim: BossAnim =
    boss.status === 'pacified'
      ? 'defeated'
      : attackPhase === 'impact'
        ? 'damaged'
        : 'idle';

  const triggerCompanionAttackSequence = (
    ability: CompanionAbility,
    bannerText: string,
    onImpactApply: () => void
  ) => {
    if (attackPhase !== 'idle') return;
    setActiveAbility(ability);
    const damageChip = bannerText.split('·')[0]?.trim() || bannerText;

    if (state.reducedMotion) {
      soundEngine.playSfx('boss-hit');
      onImpactApply();
      setLastDamageText(damageChip);
      setArenaBanner(bannerText);
      window.setTimeout(() => {
        setArenaBanner(null);
        setLastDamageText(null);
      }, 2600);
      return;
    }

    // 6-step Companion Attack Sequence
    setAttackPhase('charging');
    soundEngine.playSfx('aura-charge');

    window.setTimeout(() => {
      setAttackPhase('firing');
    }, 380);

    window.setTimeout(() => {
      setAttackPhase('impact');
      setLastDamageText(damageChip);
      soundEngine.playSfx('boss-hit');
      onImpactApply();
    }, 760);

    window.setTimeout(() => {
      setAttackPhase('celebrating');
      soundEngine.playSfx('reward');
      setArenaBanner(bannerText);
    }, 1150);

    window.setTimeout(() => {
      setAttackPhase('idle');
      setArenaBanner(null);
      setLastDamageText(null);
    }, 2800);
  };

  const sortedMissions = [...boss.missions].sort((a, b) => a.order - b.order);

  // Ready claimable mission for the active boss
  const readyMission = sortedMissions.find(
    (m) => getEffectiveMissionStatus(m, boss, evalCtx) === 'completed'
  );

  return (
    <ModularRoomFrame
      destination="battle"
      title="Battle District — Shared Battle Arena"
      subtitle="All four Financial Shadows active · Complete financial objectives to power strikes"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
      headerAction={
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onNavigate('economy')}
            className="px-3 py-1.5 rounded-lg text-xs font-medium border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer whitespace-nowrap"
          >
            Economy Terminal
          </button>
          <button
            type="button"
            onClick={() => onNavigate('simulator')}
            className="px-3 py-1.5 rounded-lg text-xs font-medium border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer whitespace-nowrap"
          >
            Future Simulator
          </button>
        </div>
      }
    >
      {/* 4 Simultaneous Boss Selector Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3" role="tablist" aria-label="Select boss encounter">
        {state.bosses.map((b) => {
          const selected = b.id === boss.id;
          return (
            <button
              key={b.id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => handleBossTabSelect(b.id)}
              className={`p-3 rounded-xl border text-left transition-colors cursor-pointer ${
                selected
                  ? 'border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)]'
                  : 'border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:border-[var(--border-strong)]'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-display text-sm font-semibold text-[var(--text-primary)] truncate">
                  {b.name}
                </span>
                <span className="font-mono-num text-xs text-[var(--text-secondary)]">
                  {b.currentHp}/{b.maxHp}
                </span>
              </div>
              <div className="text-[11px] text-[var(--text-muted)] truncate mt-0.5">
                {b.status === 'pacified' ? 'Pacified · Trophy Earned' : b.subtitle}
              </div>
              <div className="mt-2 h-1.5 rounded-full bg-black/45 overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-300"
                  style={{
                    width: `${Math.round((b.currentHp / b.maxHp) * 100)}%`,
                    backgroundColor: b.accentColor,
                  }}
                />
              </div>
            </button>
          );
        })}
      </div>

      {/* Shared Transforming Battle Arena Stage */}
      <div
        className="relative rounded-2xl border p-5 sm:p-6 overflow-hidden transition-all duration-500"
        style={{
          background: arenaStyle.bgGradient,
          borderColor: arenaStyle.borderAccent,
        }}
        data-testid="shared-battle-arena"
      >
        {/* Top Arena Encounter Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-white/10">
          <div>
            <div className="text-xs text-[var(--text-muted)]">{arenaStyle.environmentLabel}</div>
            <div className="font-display text-xl font-bold text-[var(--text-primary)]">
              {boss.name} · {boss.sizeLabel} Shadow
            </div>
          </div>

          <div className="w-full sm:w-72 space-y-1.5">
            <div className="flex items-center justify-between text-xs font-mono-num">
              <span className="text-[var(--text-secondary)]">Boss HP</span>
              <span className="font-bold text-[var(--text-primary)]">
                {boss.currentHp} / {boss.maxHp}
              </span>
            </div>
            <div className="h-3 rounded-full bg-black/60 border border-white/15 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: `${Math.round((boss.currentHp / boss.maxHp) * 100)}%`,
                  backgroundColor: boss.accentColor,
                }}
              />
            </div>
          </div>
        </div>

        {/* Center Combat Stage: Explorer + Companion vs Boss */}
        <div className="relative py-6 px-2 flex flex-col sm:flex-row items-center justify-between gap-6 min-h-[230px]">
          {/* Left: Explorer & Companion */}
          <div className="flex items-end gap-3 z-10">
            <PlayerAvatarSvg
              config={state.avatar}
              pose={avatarPose}
              size={128}
              reducedMotion={state.reducedMotion}
            />
            <div className="mb-10 relative">
              <CompanionSvg
                config={state.companion}
                mood={companionMood}
                size={84}
                reducedMotion={state.reducedMotion}
              />
              {attackPhase === 'charging' && (
                <div
                  className="absolute inset-0 rounded-full animate-ping opacity-45"
                  style={{ backgroundColor: arenaStyle.abilityAccent }}
                />
              )}
            </div>
          </div>

          {/* Center Magical Projectile Beam during Firing */}
          {attackPhase === 'firing' && !state.reducedMotion && (
            <motion.div
              className="hidden sm:block h-2 rounded-full flex-1 mx-4"
              style={{
                background: `linear-gradient(90deg, ${state.companion.bodyColor}, ${arenaStyle.abilityAccent})`,
                boxShadow: `0 0 18px ${arenaStyle.abilityAccent}`,
              }}
              initial={{ scaleX: 0, opacity: 0.4, originX: 0 }}
              animate={{ scaleX: 1, opacity: 1 }}
              transition={{ duration: 0.3 }}
            />
          )}

          {/* Right: Boss Creature */}
          <div className="relative flex flex-col items-center z-10">
            {(attackPhase === 'impact' || attackPhase === 'celebrating') && lastDamageText && (
              <div className="mb-1 px-2.5 py-1 rounded-md bg-amber-500 text-slate-950 font-mono-num text-xs font-bold shadow-lg">
                {lastDamageText}
              </div>
            )}
            <BossSvg
              bossId={boss.id}
              animState={bossAnim}
              size={bossSize}
              reducedMotion={state.reducedMotion}
            />
            {boss.status === 'pacified' && (
              <div className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                <Trophy className="w-3.5 h-3.5" />
                <span>Pacified · {boss.trophyTitle}</span>
              </div>
            )}
          </div>

          {/* Encounter Intro Flare */}
          {encounterFlare && !state.reducedMotion && (
            <motion.div
              className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center"
              initial={{ opacity: 0, scale: 0.92 }}
              animate={{ opacity: [0, 1, 0], scale: [0.92, 1.02, 1.05] }}
              transition={{ duration: 0.72 }}
            >
              <div
                className="px-6 py-2.5 rounded-xl border bg-black/80 font-display text-lg font-bold text-white shadow-2xl"
                style={{ borderColor: boss.accentColor }}
              >
                Shadow Engaged · {boss.name}
              </div>
            </motion.div>
          )}

          {/* Reward / Hit Banner */}
          {arenaBanner && (
            <div
              role="status"
              className="absolute top-2 left-1/2 -translate-x-1/2 px-4 py-2 rounded-lg bg-black/85 border border-[var(--accent-primary)] text-xs font-semibold text-[var(--text-primary)] shadow-xl z-20 whitespace-nowrap"
            >
              {activeAbility}: {arenaBanner}
            </div>
          )}
        </div>

        {/* Companion Ability Controls (Respecting Quest Criteria) */}
        <div className="pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-3">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 flex-1">
            {ABILITY_INFO.map((ab) => {
              const matchingReady =
                readyMission && readyMission.ability === ab.name ? readyMission : null;
              return (
                <button
                  key={ab.name}
                  type="button"
                  disabled={!matchingReady || attackPhase !== 'idle'}
                  onClick={() => {
                    if (!matchingReady) return;
                    const tokens = calculateQuestTokenReward(
                      matchingReady.baseTokens,
                      state.flexiFiMode
                    );
                    triggerCompanionAttackSequence(
                      ab.name,
                      `-${matchingReady.damage} HP · +${tokens} FT`,
                      () => onClaimBossMission(boss.id, matchingReady.id)
                    );
                  }}
                  className={`px-3 py-2 rounded-lg border text-left transition-colors ${
                    matchingReady
                      ? 'border-[var(--accent-primary)] bg-[var(--accent-primary)] text-slate-950 cursor-pointer hover:brightness-110'
                      : 'border-white/10 bg-black/30 text-[var(--text-muted)] opacity-75 cursor-not-allowed'
                  }`}
                >
                  <div className="text-xs font-semibold whitespace-nowrap">{ab.name}</div>
                  <div
                    className={`text-[10px] truncate ${
                      matchingReady ? 'text-slate-900' : 'text-[var(--text-muted)]'
                    }`}
                  >
                    {matchingReady ? `Ready (-${matchingReady.damage} HP)` : ab.role}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Mission Sequence vs Daily/Weekly/Milestone Quests Tabs */}
      <div className="space-y-4">
        <div className="flex items-center gap-2 border-b border-[var(--border-subtle)] pb-2">
          <button
            type="button"
            onClick={() => setActiveTab('boss')}
            className={`px-4 py-2 rounded-lg text-sm font-medium cursor-pointer ${
              activeTab === 'boss'
                ? 'bg-[var(--accent-primary)] text-slate-950 font-semibold'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
          >
            {boss.name} Sequential Missions
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('quests')}
            className={`px-4 py-2 rounded-lg text-sm font-medium cursor-pointer ${
              activeTab === 'quests'
                ? 'bg-[var(--accent-primary)] text-slate-950 font-semibold'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
          >
            Daily, Weekly & Milestone Quests
          </button>
        </div>

        {activeTab === 'boss' ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {sortedMissions.map((mission) => {
              const unlocked = isMissionUnlocked(boss, mission);
              const effectiveStatus = getEffectiveMissionStatus(mission, boss, evalCtx);
              const progress = evaluateRuleProgress(mission.rule, evalCtx);
              const tokenReward = calculateQuestTokenReward(
                mission.baseTokens,
                state.flexiFiMode
              );
              const acceptable = canAcceptBossMission(boss, mission.id);

              return (
                <div
                  key={mission.id}
                  className={`p-4 rounded-xl border space-y-3 ${
                    effectiveStatus === 'claimed'
                      ? 'border-emerald-500/35 bg-emerald-950/15'
                      : effectiveStatus === 'completed'
                        ? 'border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)]'
                        : 'border-[var(--border-subtle)] bg-[var(--bg-surface)]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="text-xs text-[var(--text-muted)]">
                        Mission {mission.order} of 4 · {mission.ability} · -{mission.damage} HP
                      </div>
                      <h3 className="font-display text-base font-semibold text-[var(--text-primary)] mt-0.5">
                        {mission.title}
                      </h3>
                    </div>
                    <span className="font-mono-num text-xs font-semibold text-[var(--accent-secondary)] shrink-0">
                      +{tokenReward} FT
                    </span>
                  </div>

                  <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                    {mission.description}
                  </p>

                  {/* Transparent Evaluation Progress */}
                  <div className="p-2.5 rounded-lg bg-black/30 space-y-1.5">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-[var(--text-muted)]">Evaluation</span>
                      <span className="font-mono-num text-[var(--text-primary)]">
                        {progress.summary}
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-black/50 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[var(--accent-primary)] transition-all"
                        style={{
                          width: `${Math.round((progress.current / Math.max(1, progress.target)) * 100)}%`,
                        }}
                      />
                    </div>
                  </div>

                  {/* Lifecycle Action Buttons */}
                  <div className="flex items-center justify-between gap-2 pt-1">
                    {!unlocked ? (
                      <span className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
                        <Lock className="w-3.5 h-3.5" />
                        <span>Complete Mission {mission.order - 1} first</span>
                      </span>
                    ) : effectiveStatus === 'claimed' ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-400">
                        <Check className="w-3.5 h-3.5" />
                        <span>Reward Claimed</span>
                      </span>
                    ) : effectiveStatus === 'available' && acceptable ? (
                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('click');
                          onAcceptBossMission(boss.id, mission.id);
                        }}
                        className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-[var(--bg-surface-elevated)] border border-[var(--border-strong)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer"
                      >
                        Accept Mission
                      </button>
                    ) : effectiveStatus === 'completed' ? (
                      <button
                        type="button"
                        disabled={attackPhase !== 'idle'}
                        onClick={() => {
                          triggerCompanionAttackSequence(
                            mission.ability,
                            `-${mission.damage} HP · +${tokenReward} FT`,
                            () => onClaimBossMission(boss.id, mission.id)
                          );
                        }}
                        className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 cursor-pointer"
                      >
                        <Swords className="w-3.5 h-3.5" />
                        <span>Strike with {mission.ability}</span>
                      </button>
                    ) : (
                      <div className="flex items-center justify-between w-full gap-2">
                        <span className="text-xs text-[var(--accent-primary)]">In Progress</span>
                        <button
                          type="button"
                          onClick={() => onAbandonBossMission(boss.id, mission.id)}
                          className="text-xs text-[var(--text-muted)] hover:text-rose-300 cursor-pointer"
                        >
                          Abandon
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {state.sideQuests.map((quest) => {
              const effectiveStatus = getEffectiveSideQuestStatus(quest, evalCtx);
              const progress = evaluateRuleProgress(quest.rule, evalCtx);
              const tokenReward = calculateQuestTokenReward(
                quest.baseTokens,
                state.flexiFiMode
              );

              return (
                <div
                  key={quest.id}
                  className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="text-xs text-[var(--text-muted)]">
                        {quest.category} · {quest.deadlineLabel} · {quest.ability}
                      </div>
                      <h3 className="font-display text-base font-semibold text-[var(--text-primary)] mt-0.5">
                        {quest.title}
                      </h3>
                    </div>
                    <span className="font-mono-num text-xs font-semibold text-[var(--accent-secondary)]">
                      +{tokenReward} FT
                    </span>
                  </div>

                  <p className="text-xs text-[var(--text-secondary)]">{quest.description}</p>

                  <div className="p-2.5 rounded-lg bg-black/30 flex items-center justify-between text-[11px]">
                    <span className="text-[var(--text-muted)]">Progress</span>
                    <span className="font-mono-num text-[var(--text-primary)]">
                      {progress.summary}
                    </span>
                  </div>

                  <div className="flex items-center justify-between gap-2">
                    {effectiveStatus === 'claimed' ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-400">
                        <Check className="w-3.5 h-3.5" />
                        <span>Reward Claimed</span>
                      </span>
                    ) : effectiveStatus === 'available' ? (
                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('click');
                          onAcceptSideQuest(quest.id);
                        }}
                        className="px-3.5 py-1.5 rounded-lg text-xs font-semibold border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] cursor-pointer"
                      >
                        Accept Quest
                      </button>
                    ) : effectiveStatus === 'completed' ? (
                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('reward');
                          onClaimSideQuest(quest.id);
                        }}
                        className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-slate-950 cursor-pointer"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        <span>Claim +{tokenReward} FT</span>
                      </button>
                    ) : (
                      <div className="flex items-center justify-between w-full">
                        <span className="text-xs text-[var(--accent-primary)]">In Progress</span>
                        <button
                          type="button"
                          onClick={() => onAbandonSideQuest(quest.id)}
                          className="text-xs text-[var(--text-muted)] hover:text-rose-300 cursor-pointer"
                        >
                          Abandon
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </ModularRoomFrame>
  );
}
