import { AlertTriangle, Check, Sparkles, Trophy } from 'lucide-react';
import type { AuraRupeeState, VaultUnlockItem } from '../../types/aurarupee';
import { getExplorerTier, TIER_THRESHOLDS } from '../../engine/financeEngine';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { soundEngine } from '../../audio/soundEngine';

interface AchievementVaultRoomProps {
  state: AuraRupeeState;
  onExitToPlaza: () => void;
  onUnlockVaultItem: (itemId: string) => void;
  onEquipVaultItem: (item: VaultUnlockItem) => void;
}

export function AchievementVaultRoom({
  state,
  onExitToPlaza,
  onUnlockVaultItem,
  onEquipVaultItem,
}: AchievementVaultRoomProps) {
  const tierInfo = getExplorerTier(state.flexTokens);

  const isEquipped = (item: VaultUnlockItem): boolean => {
    switch (item.category) {
      case 'Avatar Accessory':
        return state.avatar.accessory === item.valueKey;
      case 'Avatar Aura':
        return state.avatar.auraEffect === item.valueKey;
      case 'Companion Accessory':
        return state.companion.accessory === item.valueKey;
      case 'Companion Aura':
        return state.companion.auraEffect === item.valueKey;
    }
  };

  const currentTierFloor =
    TIER_THRESHOLDS.find((t) => t.tier === tierInfo.tier)?.minTokens ?? 0;

  return (
    <ModularRoomFrame
      destination="vault"
      title="Achievement Vault — Rewards & Progression"
      subtitle="Spend Flex Tokens on Explorer & Crystal Wisp gear, inspect tier thresholds, and audit your Reward Ledger"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
    >
      {/* Tier & Balance Banner */}
      <div className="p-5 sm:p-6 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
        <div className="md:col-span-5 space-y-1">
          <div className="inline-flex items-center gap-2 text-xs font-medium text-[var(--accent-primary)]">
            <Trophy className="w-4 h-4" />
            <span>Current Tier: {tierInfo.tier}</span>
          </div>
          <div className="font-mono-num text-3xl sm:text-4xl font-bold text-[var(--text-primary)]">
            {state.flexTokens.toLocaleString('en-IN')} FT
          </div>
          <div className="text-xs text-[var(--text-muted)]">
            {tierInfo.nextTier
              ? `${tierInfo.tokensToNext.toLocaleString('en-IN')} FT until ${tierInfo.nextTier} Tier`
              : 'Highest Platinum Explorer Tier reached'}
          </div>
        </div>

        <div className="md:col-span-7 space-y-2">
          <div className="grid grid-cols-4 gap-2 text-center text-xs">
            {TIER_THRESHOLDS.map((t) => {
              const reached = state.flexTokens >= t.minTokens;
              return (
                <div
                  key={t.tier}
                  className={`p-2 rounded-lg border ${
                    t.tier === tierInfo.tier
                      ? 'border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] font-semibold'
                      : reached
                        ? 'border-emerald-500/35 text-emerald-300'
                        : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
                  }`}
                >
                  <div>{t.tier}</div>
                  <div className="font-mono-num text-[11px]">{t.minTokens}+ FT</div>
                </div>
              );
            })}
          </div>
          <div className="h-2 rounded-full bg-black/45 overflow-hidden">
            <div
              className="h-full rounded-full bg-[var(--accent-primary)] transition-all"
              style={{ width: `${tierInfo.progressPercent}%` }}
            />
          </div>
        </div>
      </div>

      {/* Unlockable Cosmetics Grid */}
      <section className="space-y-3">
        <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
          Explorer & Companion Gear
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {state.vaultItems.map((item) => {
            const affordable = state.flexTokens >= item.cost;
            const equipped = isEquipped(item);
            const wouldDropTier =
              !item.unlocked && affordable && state.flexTokens - item.cost < currentTierFloor;

            return (
              <div
                key={item.id}
                className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] flex flex-col justify-between space-y-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                    <span>{item.category}</span>
                    <span className="font-mono-num font-semibold text-[var(--accent-secondary)]">
                      {item.cost} FT
                    </span>
                  </div>
                  <h3 className="font-display text-base font-semibold text-[var(--text-primary)]">
                    {item.name}
                  </h3>
                  <p className="text-xs text-[var(--text-secondary)]">{item.description}</p>
                </div>

                {wouldDropTier && (
                  <div className="flex items-center gap-1.5 text-[11px] text-amber-300">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                    <span>Spending drops balance below {tierInfo.tier} ({currentTierFloor} FT)</span>
                  </div>
                )}

                {item.unlocked ? (
                  <button
                    type="button"
                    disabled={equipped}
                    onClick={() => {
                      soundEngine.playSfx('click');
                      onEquipVaultItem(item);
                    }}
                    className={`w-full px-3 py-2 rounded-lg text-xs font-semibold inline-flex items-center justify-center gap-1.5 ${
                      equipped
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                        : 'bg-[var(--bg-surface-elevated)] border border-[var(--border-strong)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer'
                    }`}
                  >
                    <Check className="w-3.5 h-3.5" />
                    <span>{equipped ? 'Equipped' : 'Equip Item'}</span>
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={!affordable}
                    onClick={() => {
                      soundEngine.playSfx('reward');
                      onUnlockVaultItem(item.id);
                    }}
                    className={`w-full px-3 py-2 rounded-lg text-xs font-semibold inline-flex items-center justify-center gap-1.5 ${
                      affordable
                        ? 'bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 cursor-pointer'
                        : 'bg-black/30 text-[var(--text-muted)] border border-[var(--border-subtle)] cursor-not-allowed'
                    }`}
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>{affordable ? `Unlock (${item.cost} FT)` : `Need ${item.cost - state.flexTokens} more FT`}</span>
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Auditable Reward Ledger */}
      <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
        <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
          Reward Ledger ({state.rewardLedger.length})
        </h2>
        <div className="divide-y divide-[var(--border-subtle)]">
          {state.rewardLedger.map((entry) => (
            <div
              key={entry.id}
              className="py-2.5 flex items-center justify-between gap-4 text-sm"
            >
              <div>
                <div className="font-medium text-[var(--text-primary)]">{entry.title}</div>
                <div className="text-xs text-[var(--text-muted)]">
                  {entry.date} · {entry.kind}
                  {entry.multiplierUsed !== undefined ? ` · ×${entry.multiplierUsed.toFixed(1)}` : ''}
                </div>
              </div>
              <div
                className={`font-mono-num font-semibold ${
                  entry.deltaTokens >= 0 ? 'text-emerald-400' : 'text-amber-300'
                }`}
              >
                {entry.deltaTokens >= 0 ? `+${entry.deltaTokens}` : entry.deltaTokens} FT
              </div>
            </div>
          ))}
        </div>
      </section>
    </ModularRoomFrame>
  );
}
