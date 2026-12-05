import { useEffect, useState } from 'react';
import { Clock, PiggyBank, ShoppingBag, Sparkles, XCircle } from 'lucide-react';
import type {
  AuraRupeeState,
  DecisionLabResult,
  ExpenseCategory,
  SavingsGoal,
  Transaction,
  WatchlistItem,
} from '../../types/aurarupee';
import {
  ALL_CATEGORIES,
  evaluateDecisionLabPurchase,
  isCategoryEssentialByDefault,
} from '../../engine/financeEngine';
import { simulateDecisionApi } from '../../api/client';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { soundEngine } from '../../audio/soundEngine';

interface FutureSimulatorRoomProps {
  state: AuraRupeeState;
  onExitToPlaza: () => void;
  onAddToWatchlist: (item: Omit<WatchlistItem, 'id'>) => void;
  onUpdateWatchlistStatus: (id: string, status: WatchlistItem['status']) => void;
  onLogPurchaseNow: (tx: Omit<Transaction, 'id'>) => void;
  onBoostSavingsGoal: (amount: number) => void;
  onUpdateSavingsGoal: (goal: SavingsGoal) => void;
}

export function FutureSimulatorRoom({
  state,
  onExitToPlaza,
  onAddToWatchlist,
  onUpdateWatchlistStatus,
  onLogPurchaseNow,
  onBoostSavingsGoal,
  onUpdateSavingsGoal,
}: FutureSimulatorRoomProps) {
  const [itemTitle, setItemTitle] = useState('Studio Headphones');
  const [itemAmount, setItemAmount] = useState('2200');
  const [itemCategory, setItemCategory] = useState<ExpenseCategory>('Shopping & Gear');
  const [simError, setSimError] = useState('');
  const [actionNotice, setActionNotice] = useState('');

  const [goalDraft, setGoalDraft] = useState<SavingsGoal>(state.savingsGoal);
  const [serverSim, setServerSim] = useState<DecisionLabResult | null>(null);

  const numericAmount = Math.max(0, Number(itemAmount) || 0);
  const localSimulation = evaluateDecisionLabPurchase({
    title: itemTitle.trim() || 'Planned Item',
    amount: numericAmount,
    category: itemCategory,
    transactions: state.transactions,
    budgets: state.budgets,
    savingsGoal: state.savingsGoal,
  });

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      simulateDecisionApi({
        title: itemTitle.trim() || 'Planned Item',
        amount: numericAmount,
        category: itemCategory,
        transactions: state.transactions,
        budgets: state.budgets,
        savingsGoal: state.savingsGoal,
        flexiFiMode: state.flexiFiMode,
      })
        .then((res) => {
          if (active) setServerSim(res);
        })
        .catch(() => {
          if (active) setServerSim(null);
        });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [itemTitle, numericAmount, itemCategory, state.transactions, state.budgets, state.savingsGoal, state.flexiFiMode]);

  const simulation = serverSim ?? localSimulation;

  const validateInput = (): boolean => {
    if (!itemTitle.trim()) {
      setSimError('Enter an item name to simulate.');
      return false;
    }
    if (numericAmount <= 0) {
      setSimError('Enter a valid amount greater than ₹0.');
      return false;
    }
    setSimError('');
    return true;
  };

  const notify = (msg: string) => {
    setActionNotice(msg);
    window.setTimeout(() => setActionNotice(''), 3000);
  };

  return (
    <ModularRoomFrame
      destination="simulator"
      title="Future Simulator — Decision Lab"
      subtitle="Compare Buy Now, Wait 7 Days, and Save Towards Goal before spending"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
    >
      {/* Purchase Input Bar */}
      <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            Simulate Potential Purchase
          </h2>
          {actionNotice && (
            <span role="status" className="text-xs font-medium text-emerald-400">
              {actionNotice}
            </span>
          )}
        </div>

        {simError && (
          <div role="alert" className="p-2.5 rounded-lg bg-rose-500/15 border border-rose-400/40 text-xs text-rose-200">
            {simError}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="space-y-1.5">
            <label htmlFor="sim-item" className="block text-xs font-medium text-[var(--text-secondary)]">
              Item Name
            </label>
            <input
              id="sim-item"
              type="text"
              value={itemTitle}
              onChange={(e) => setItemTitle(e.target.value)}
              placeholder="e.g., Wireless Earbuds"
              className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="sim-amount" className="block text-xs font-medium text-[var(--text-secondary)]">
              Cost (₹)
            </label>
            <input
              id="sim-amount"
              type="number"
              min="1"
              value={itemAmount}
              onChange={(e) => setItemAmount(e.target.value)}
              className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm font-mono-num text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="sim-category" className="block text-xs font-medium text-[var(--text-secondary)]">
              Category
            </label>
            <select
              id="sim-category"
              value={itemCategory}
              onChange={(e) => setItemCategory(e.target.value as ExpenseCategory)}
              className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
            >
              {ALL_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>

        {simulation.contextualTip && (
          <div className="p-3 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-xs text-[var(--text-secondary)] flex items-center justify-between gap-3">
            <span>{simulation.contextualTip}</span>
            {simulation.essentialProtected && (
              <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 font-semibold shrink-0">
                Essential Protected
              </span>
            )}
          </div>
        )}
      </section>

      {/* 3-Way Comparison Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Buy Now */}
        <div className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-amber-300">
              <ShoppingBag className="w-4 h-4" />
              <span>Option 1 · Buy Now</span>
            </div>
            <div className="font-mono-num text-2xl font-bold text-[var(--text-primary)]">
              {simulation.buyNow.exceedsBudget
                ? `-₹${simulation.buyNow.overrunAmount.toLocaleString('en-IN')} Over Cap`
                : `₹${simulation.buyNow.remainingCategoryBudget.toLocaleString('en-IN')} Left`}
            </div>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              {simulation.buyNow.summary}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              if (!validateInput()) return;
              soundEngine.playSfx('click');
              onLogPurchaseNow({
                title: itemTitle.trim(),
                amount: Math.round(numericAmount),
                category: itemCategory,
                date: '2026-12-04',
                isEssential: isCategoryEssentialByDefault(itemCategory),
                reviewed: true,
              });
              notify(`Logged "${itemTitle.trim()}" in Economy Terminal`);
            }}
            className="w-full px-4 py-2 rounded-lg text-xs font-semibold border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer"
          >
            Log Purchase Now
          </button>
        </div>

        {/* Wait 7 Days */}
        <div className="p-5 rounded-xl border border-[var(--accent-primary)] bg-[var(--bg-surface-elevated)] flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-[var(--accent-primary)]">
              <Clock className="w-4 h-4" />
              <span>Option 2 · Wait 7 Days</span>
            </div>
            <div className="font-mono-num text-2xl font-bold text-[var(--text-primary)]">
              ₹{simulation.wait7Days.potentialSavings.toLocaleString('en-IN')} Held
            </div>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              {simulation.wait7Days.summary}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              if (!validateInput()) return;
              soundEngine.playSfx('enter');
              onAddToWatchlist({
                title: itemTitle.trim(),
                amount: Math.round(numericAmount),
                category: itemCategory,
                createdDate: '2026-12-04',
                daysRemaining: 7,
                status: 'waiting',
              });
              notify(`Added "${itemTitle.trim()}" to 7-Day Watchlist`);
            }}
            className="w-full px-4 py-2 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 cursor-pointer"
          >
            Add to 7-Day Watchlist
          </button>
        </div>

        {/* Save Towards Goal */}
        <div className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-emerald-400">
              <PiggyBank className="w-4 h-4" />
              <span>Option 3 · Save Towards Goal</span>
            </div>
            <div className="font-mono-num text-2xl font-bold text-emerald-400">
              {simulation.saveTowardsGoal.goalCompletionPercent}% Funded
            </div>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              {simulation.saveTowardsGoal.summary}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              if (!validateInput()) return;
              soundEngine.playSfx('reward');
              onBoostSavingsGoal(Math.round(numericAmount));
              notify(`Allocated ₹${Math.round(numericAmount).toLocaleString('en-IN')} toward ${state.savingsGoal.title}`);
            }}
            className="w-full px-4 py-2 rounded-lg text-xs font-semibold border border-emerald-400/50 bg-emerald-500/15 text-emerald-200 hover:bg-emerald-500/25 cursor-pointer"
          >
            Redirect to Savings Goal
          </button>
        </div>
      </div>

      {/* Bottom Split: 7-Day Cooling-Off Watchlist + Savings Goal Config */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-7 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
          <h3 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            7-Day Cooling-Off Watchlist ({state.watchlist.length})
          </h3>

          {state.watchlist.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)] py-6 text-center border border-dashed border-[var(--border-subtle)] rounded-xl">
              No items in your cooling-off watchlist yet. Use "Add to 7-Day Watchlist" above.
            </p>
          ) : (
            <div className="divide-y divide-[var(--border-subtle)]">
              {state.watchlist.map((item) => (
                <div
                  key={item.id}
                  className="py-3 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <div className="font-medium text-sm text-[var(--text-primary)]">
                      {item.title}
                    </div>
                    <div className="text-xs text-[var(--text-muted)]">
                      {item.category} · ₹{item.amount.toLocaleString('en-IN')} ·{' '}
                      {item.status === 'waiting'
                        ? `${item.daysRemaining} days left`
                        : item.status === 'skipped'
                          ? 'Skipped & Saved'
                          : 'Purchased'}
                    </div>
                  </div>

                  {item.status === 'waiting' && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('reward');
                          onUpdateWatchlistStatus(item.id, 'skipped');
                        }}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500/20 border border-emerald-400/50 text-emerald-200 cursor-pointer"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        <span>Skip & Save</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('click');
                          onUpdateWatchlistStatus(item.id, 'bought');
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-[var(--border-subtle)] text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                        <span>Bought</span>
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="lg:col-span-5 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
          <h3 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            Active Savings Goal
          </h3>
          <div className="space-y-3">
            <div className="space-y-1">
              <label htmlFor="goal-title" className="text-xs text-[var(--text-secondary)]">
                Goal Title
              </label>
              <input
                id="goal-title"
                type="text"
                value={goalDraft.title}
                onChange={(e) => setGoalDraft({ ...goalDraft, title: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)]"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label htmlFor="goal-target" className="text-xs text-[var(--text-secondary)]">
                  Target (₹)
                </label>
                <input
                  id="goal-target"
                  type="number"
                  min="100"
                  value={goalDraft.targetAmount}
                  onChange={(e) =>
                    setGoalDraft({
                      ...goalDraft,
                      targetAmount: Math.max(100, Number(e.target.value) || 0),
                    })
                  }
                  className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm font-mono-num text-[var(--text-primary)]"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="goal-saved" className="text-xs text-[var(--text-secondary)]">
                  Saved So Far (₹)
                </label>
                <input
                  id="goal-saved"
                  type="number"
                  min="0"
                  value={goalDraft.currentSaved}
                  onChange={(e) =>
                    setGoalDraft({
                      ...goalDraft,
                      currentSaved: Math.max(0, Number(e.target.value) || 0),
                    })
                  }
                  className="w-full px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm font-mono-num text-[var(--text-primary)]"
                />
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                soundEngine.playSfx('click');
                onUpdateSavingsGoal(goalDraft);
                notify('Savings goal updated');
              }}
              className="w-full px-4 py-2 rounded-lg text-xs font-semibold border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] cursor-pointer"
            >
              Update Savings Goal
            </button>
          </div>
        </section>
      </div>
    </ModularRoomFrame>
  );
}
