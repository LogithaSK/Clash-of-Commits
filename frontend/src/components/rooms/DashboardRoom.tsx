import { ArrowRight, ShieldCheck, Swords } from 'lucide-react';
import type {
  AuraRupeeState,
  BossId,
  DestinationId,
  FinancialDnaReport,
} from '../../types/aurarupee';
import {
  ALL_CATEGORIES,
  getCategorySpending,
  getTotalSpending,
  isCategoryEssentialByDefault,
  isTransactionEssential,
} from '../../engine/financeEngine';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { BossSvg } from '../characters/BossSvg';

interface DashboardRoomProps {
  state: AuraRupeeState;
  dna: FinancialDnaReport;
  onExitToPlaza: () => void;
  onNavigate: (dest: DestinationId) => void;
  onSelectBossInArena: (bossId: BossId) => void;
}

export function DashboardRoom({
  state,
  dna,
  onExitToPlaza,
  onNavigate,
  onSelectBossInArena,
}: DashboardRoomProps) {
  const totals = getTotalSpending(state.transactions);
  const catSpend = getCategorySpending(state.transactions);
  const remainingIncome = state.monthlyIncome - totals.total;
  const goalPct =
    state.savingsGoal.targetAmount > 0
      ? Math.min(100, Math.round((state.savingsGoal.currentSaved / state.savingsGoal.targetAmount) * 100))
      : 0;

  return (
    <ModularRoomFrame
      destination="dashboard"
      title="Nexus Plaza — Financial Overview"
      subtitle="Daily Rupee balance, budget guardrails, and active Financial Shadow status"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
      headerAction={
        <button
          type="button"
          onClick={() => onNavigate('economy')}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 cursor-pointer whitespace-nowrap"
        >
          <span>Add Transaction</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      }
    >
      {/* Top 4-KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <div className="text-xs text-[var(--text-muted)]">Monthly Inflow</div>
          <div className="mt-1 font-mono-num text-2xl font-bold text-[var(--text-primary)]">
            ₹{state.monthlyIncome.toLocaleString('en-IN')}
          </div>
          <div className="mt-1 text-xs text-[var(--text-secondary)]">
            Remaining ₹{remainingIncome.toLocaleString('en-IN')}
          </div>
        </div>

        <div className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <div className="text-xs text-[var(--text-muted)]">Total Tracked Spend</div>
          <div className="mt-1 font-mono-num text-2xl font-bold text-[var(--text-primary)]">
            ₹{totals.total.toLocaleString('en-IN')}
          </div>
          <div className="mt-1 text-xs text-[var(--text-secondary)] font-mono-num">
            Essential ₹{totals.essential.toLocaleString('en-IN')} · Flex ₹{totals.discretionary.toLocaleString('en-IN')}
          </div>
        </div>

        <div className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <div className="text-xs text-[var(--text-muted)]">Savings Goal Progress</div>
          <div className="mt-1 font-mono-num text-2xl font-bold text-[var(--accent-primary)]">
            {goalPct}%
          </div>
          <div className="mt-1 text-xs text-[var(--text-secondary)] truncate">
            ₹{state.savingsGoal.currentSaved.toLocaleString('en-IN')} / ₹{state.savingsGoal.targetAmount.toLocaleString('en-IN')}
          </div>
        </div>

        <div className="p-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)]">
          <div className="text-xs text-[var(--text-muted)]">Financial DNA Archetype</div>
          <div className="mt-1 font-display text-xl font-bold text-[var(--accent-secondary)]">
            {dna.archetype}
          </div>
          <div className="mt-1 text-xs text-[var(--text-secondary)]">
            Essential share {dna.essentialSharePercent}%
          </div>
        </div>
      </div>

      {/* Main 2-Column Split: Budgets + Active Bosses */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Category Budget Progress */}
        <section className="lg:col-span-6 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Category Budgets
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('economy')}
              className="text-xs font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
            >
              Edit Budgets
            </button>
          </div>

          <div className="space-y-3">
            {ALL_CATEGORIES.map((cat) => {
              const spent = catSpend[cat] ?? 0;
              const cap = state.budgets[cat] ?? 1;
              const pct = Math.min(100, Math.round((spent / Math.max(1, cap)) * 100));
              const essential = isCategoryEssentialByDefault(cat);
              const over = spent > cap;

              return (
                <div key={cat} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1.5 font-medium text-[var(--text-primary)]">
                      {essential && <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />}
                      <span>{cat}</span>
                    </span>
                    <span className="font-mono-num text-[var(--text-secondary)]">
                      ₹{spent.toLocaleString('en-IN')} / ₹{cap.toLocaleString('en-IN')}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-black/40 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{
                        width: `${pct}%`,
                        backgroundColor: essential
                          ? '#34d399'
                          : over
                            ? '#fb7185'
                            : 'var(--accent-primary)',
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Active Bosses Snapshot */}
        <section className="lg:col-span-6 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Financial Shadows
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('battle')}
              className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
            >
              <Swords className="w-3.5 h-3.5" />
              <span>Open Battle Arena</span>
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {state.bosses.map((boss) => (
              <button
                key={boss.id}
                type="button"
                onClick={() => onSelectBossInArena(boss.id)}
                className="flex items-center gap-3 p-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] hover:border-[var(--accent-primary)] text-left transition-colors cursor-pointer"
              >
                <BossSvg
                  bossId={boss.id}
                  animState={boss.status === 'pacified' ? 'defeated' : 'idle'}
                  size={56}
                  reducedMotion={state.reducedMotion}
                />
                <div className="min-w-0 flex-1">
                  <div className="font-display text-sm font-semibold text-[var(--text-primary)] truncate">
                    {boss.name}
                  </div>
                  <div className="text-xs text-[var(--text-muted)] truncate">
                    {boss.status === 'pacified' ? 'Pacified · Weekly Ready' : boss.domain}
                  </div>
                  <div className="mt-1.5 flex items-center gap-2">
                    <div className="flex-1 h-1.5 rounded-full bg-black/40 overflow-hidden">
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${Math.round((boss.currentHp / boss.maxHp) * 100)}%`,
                          backgroundColor: boss.accentColor,
                        }}
                      />
                    </div>
                    <span className="font-mono-num text-[11px] text-[var(--text-secondary)]">
                      {boss.currentHp} HP
                    </span>
                  </div>
                </div>
              </button>
            ))}
          </div>
        </section>
      </div>

      {/* Bottom Split: Recent Transactions + Financial Insight */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-7 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Recent Transactions
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('economy')}
              className="text-xs font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
            >
              View All
            </button>
          </div>
          <div className="divide-y divide-[var(--border-subtle)]">
            {state.transactions.slice(0, 5).map((tx) => {
              const essential = isTransactionEssential(tx);
              return (
                <div key={tx.id} className="py-2.5 flex items-center justify-between gap-4 text-sm">
                  <div className="min-w-0">
                    <div className="font-medium text-[var(--text-primary)] truncate">
                      {tx.title}
                    </div>
                    <div className="text-xs text-[var(--text-muted)]">
                      {tx.category} · {tx.date}
                      {essential ? ' · Protected Essential' : ''}
                    </div>
                  </div>
                  <div className="font-mono-num font-semibold text-[var(--text-primary)] shrink-0">
                    ₹{tx.amount.toLocaleString('en-IN')}
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="lg:col-span-5 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Financial Insights
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('archive')}
              className="text-xs font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
            >
              Mind Archive
            </button>
          </div>
          <ul className="space-y-2.5 text-sm text-[var(--text-secondary)] leading-relaxed">
            {dna.insights.map((line, i) => (
              <li key={i} className="p-3 rounded-lg bg-[var(--bg-surface-elevated)]">
                {line}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </ModularRoomFrame>
  );
}
