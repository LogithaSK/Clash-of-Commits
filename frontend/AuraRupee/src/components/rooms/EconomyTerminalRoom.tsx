import { useState } from 'react';
import { CheckCircle2, Pencil, Plus, Search, ShieldCheck, Trash2 } from 'lucide-react';
import type {
  AuraRupeeState,
  CategoryBudgets,
  ExpenseCategory,
  Transaction,
} from '../../types/aurarupee';
import {
  ALL_CATEGORIES,
  getCategorySpending,
  isCategoryEssentialByDefault,
  isTransactionEssential,
} from '../../engine/financeEngine';
import { ModularRoomFrame } from '../world/ModularRoomFrame';
import { soundEngine } from '../../audio/soundEngine';

interface EconomyTerminalRoomProps {
  state: AuraRupeeState;
  onExitToPlaza: () => void;
  onAddTransaction: (tx: Omit<Transaction, 'id'>) => void;
  onUpdateTransaction: (tx: Transaction) => void;
  onDeleteTransaction: (id: string) => void;
  onUpdateBudgets: (budgets: CategoryBudgets) => void;
}

export function EconomyTerminalRoom({
  state,
  onExitToPlaza,
  onAddTransaction,
  onUpdateTransaction,
  onDeleteTransaction,
  onUpdateBudgets,
}: EconomyTerminalRoomProps) {
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<'all' | ExpenseCategory>('all');
  const [essentialFilter, setEssentialFilter] = useState<'all' | 'essential' | 'discretionary'>('all');

  // Form State (Create / Edit)
  const [editingId, setEditingId] = useState<string | null>(null);
  const [title, setTitle] = useState('');
  const [amount, setAmount] = useState('');
  const [category, setCategory] = useState<ExpenseCategory>('Dining & Delivery');
  const [date, setDate] = useState('2026-12-04');
  const [isEssential, setIsEssential] = useState(false);
  const [formError, setFormError] = useState('');

  // Budget Editor State
  const [draftBudgets, setDraftBudgets] = useState<CategoryBudgets>(state.budgets);
  const [budgetSavedMsg, setBudgetSavedMsg] = useState('');

  const catSpend = getCategorySpending(state.transactions, { excludeEssential: true });

  const filtered = state.transactions.filter((tx) => {
    const matchesSearch =
      tx.title.toLowerCase().includes(search.trim().toLowerCase()) ||
      tx.category.toLowerCase().includes(search.trim().toLowerCase());
    const matchesCat = categoryFilter === 'all' || tx.category === categoryFilter;
    const essential = isTransactionEssential(tx);
    const matchesEss =
      essentialFilter === 'all' ||
      (essentialFilter === 'essential' && essential) ||
      (essentialFilter === 'discretionary' && !essential);
    return matchesSearch && matchesCat && matchesEss;
  });

  const handleCategoryChange = (nextCat: ExpenseCategory) => {
    setCategory(nextCat);
    if (!editingId) {
      setIsEssential(isCategoryEssentialByDefault(nextCat));
    }
  };

  const resetForm = () => {
    setEditingId(null);
    setTitle('');
    setAmount('');
    setCategory('Dining & Delivery');
    setDate('2026-12-04');
    setIsEssential(false);
    setFormError('');
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = title.trim();
    const numeric = Number(amount);
    if (!trimmed) {
      setFormError('Enter a transaction description.');
      return;
    }
    if (!Number.isFinite(numeric) || numeric <= 0) {
      setFormError('Enter a valid amount greater than ₹0.');
      return;
    }

    soundEngine.playSfx('click');
    if (editingId) {
      const existing = state.transactions.find((t) => t.id === editingId);
      onUpdateTransaction({
        id: editingId,
        title: trimmed,
        amount: Math.round(numeric),
        category,
        date,
        isEssential,
        reviewed: existing?.reviewed ?? true,
      });
    } else {
      onAddTransaction({
        title: trimmed,
        amount: Math.round(numeric),
        category,
        date,
        isEssential,
        reviewed: true,
      });
    }
    resetForm();
  };

  const startEdit = (tx: Transaction) => {
    setEditingId(tx.id);
    setTitle(tx.title);
    setAmount(String(tx.amount));
    setCategory(tx.category);
    setDate(tx.date);
    setIsEssential(isTransactionEssential(tx));
    setFormError('');
  };

  const handleSaveBudgets = () => {
    soundEngine.playSfx('click');
    onUpdateBudgets(draftBudgets);
    setBudgetSavedMsg('Budgets updated');
    window.setTimeout(() => setBudgetSavedMsg(''), 2500);
  };

  return (
    <ModularRoomFrame
      destination="economy"
      title="Economy Terminal — Transactions & Budgets"
      subtitle="Log expenses, protect essential spending, review entries for missions, and tune category budgets"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Add / Edit Transaction + Category Budgets */}
        <div className="lg:col-span-5 space-y-6">
          <form
            onSubmit={handleSubmit}
            className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
                {editingId ? 'Edit Transaction' : 'Log Transaction'}
              </h2>
              {editingId && (
                <button
                  type="button"
                  onClick={resetForm}
                  className="text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
                >
                  Cancel
                </button>
              )}
            </div>

            {formError && (
              <div role="alert" className="p-2.5 rounded-lg bg-rose-500/15 border border-rose-400/40 text-xs text-rose-200">
                {formError}
              </div>
            )}

            <div className="space-y-1.5">
              <label htmlFor="tx-title" className="block text-xs font-medium text-[var(--text-secondary)]">
                Description
              </label>
              <input
                id="tx-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Campus Lunch or Metro Pass"
                className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label htmlFor="tx-amount" className="block text-xs font-medium text-[var(--text-secondary)]">
                  Amount (₹)
                </label>
                <input
                  id="tx-amount"
                  type="number"
                  min="1"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  placeholder="350"
                  className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm font-mono-num text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="tx-date" className="block text-xs font-medium text-[var(--text-secondary)]">
                  Date
                </label>
                <input
                  id="tx-date"
                  type="date"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm font-mono-num text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="tx-category" className="block text-xs font-medium text-[var(--text-secondary)]">
                Category
              </label>
              <select
                id="tx-category"
                value={category}
                onChange={(e) => handleCategoryChange(e.target.value as ExpenseCategory)}
                className="w-full px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
              >
                {ALL_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat} {isCategoryEssentialByDefault(cat) ? '(Essential Default)' : ''}
                  </option>
                ))}
              </select>
            </div>

            <label className="flex items-center gap-2.5 text-xs text-[var(--text-secondary)] cursor-pointer select-none">
              <input
                type="checkbox"
                checked={isEssential}
                onChange={(e) => setIsEssential(e.target.checked)}
                className="rounded accent-[var(--accent-primary)]"
              />
              <span>Protect as Essential (never penalises boss budgets)</span>
            </label>

            <button
              type="submit"
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              <span>{editingId ? 'Save Changes' : 'Add Transaction'}</span>
            </button>
          </form>

          {/* Budget Caps Editor */}
          <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
                Category Budgets
              </h2>
              {budgetSavedMsg && (
                <span className="text-xs font-medium text-emerald-400">{budgetSavedMsg}</span>
              )}
            </div>

            <div className="space-y-3">
              {ALL_CATEGORIES.map((cat) => (
                <div key={cat} className="flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <label
                      htmlFor={`budget-${cat}`}
                      className="block text-xs font-medium text-[var(--text-primary)] truncate"
                    >
                      {cat}
                    </label>
                    <span className="text-[11px] font-mono-num text-[var(--text-muted)]">
                      Non-essential spent: ₹{(catSpend[cat] ?? 0).toLocaleString('en-IN')}
                    </span>
                  </div>
                  <input
                    id={`budget-${cat}`}
                    type="number"
                    min="0"
                    step="100"
                    value={draftBudgets[cat]}
                    onChange={(e) =>
                      setDraftBudgets({
                        ...draftBudgets,
                        [cat]: Math.max(0, Number(e.target.value) || 0),
                      })
                    }
                    className="w-28 px-2.5 py-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-right text-xs font-mono-num text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
                  />
                </div>
              ))}
            </div>

            <button
              type="button"
              onClick={handleSaveBudgets}
              className="w-full px-4 py-2 rounded-lg text-xs font-semibold border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer"
            >
              Save Budgets
            </button>
          </section>
        </div>

        {/* Right: Searchable, Filterable Transaction Ledger */}
        <section className="lg:col-span-7 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Transaction Ledger ({filtered.length})
            </h2>

            <div className="flex items-center gap-1 p-1 rounded-lg bg-[var(--bg-canvas)] border border-[var(--border-subtle)]">
              {(['all', 'essential', 'discretionary'] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setEssentialFilter(tab)}
                  className={`px-2.5 py-1 rounded-md text-xs font-medium capitalize cursor-pointer ${
                    essentialFilter === tab
                      ? 'bg-[var(--accent-primary)] text-slate-950 font-semibold'
                      : 'text-[var(--text-muted)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {tab === 'discretionary' ? 'Flex' : tab}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="search"
                aria-label="Search transactions"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search transactions..."
                className="w-full pl-9 pr-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
              />
            </div>
            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value as 'all' | ExpenseCategory)}
              className="px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
            >
              <option value="all">All Categories</option>
              {ALL_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          {filtered.length === 0 ? (
            <div className="py-12 text-center space-y-2 border border-dashed border-[var(--border-subtle)] rounded-xl">
              <p className="text-sm text-[var(--text-secondary)]">
                No transactions match your current filter.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSearch('');
                  setCategoryFilter('all');
                  setEssentialFilter('all');
                }}
                className="text-xs font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
              >
                Clear Filters
              </button>
            </div>
          ) : (
            <div className="divide-y divide-[var(--border-subtle)]">
              {filtered.map((tx) => {
                const essential = isTransactionEssential(tx);
                return (
                  <div
                    key={tx.id}
                    className="py-3 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-sm text-[var(--text-primary)] truncate">
                          {tx.title}
                        </span>
                        {essential && (
                          <span className="inline-flex items-center gap-1 text-[11px] text-emerald-400">
                            <ShieldCheck className="w-3 h-3" />
                            <span>Essential</span>
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-[var(--text-muted)]">
                        {tx.category} · {tx.date} · {tx.reviewed ? 'Reviewed' : 'Needs Review'}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="font-mono-num text-sm font-semibold text-[var(--text-primary)] mr-1">
                        ₹{tx.amount.toLocaleString('en-IN')}
                      </span>

                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('click');
                          onUpdateTransaction({ ...tx, reviewed: !tx.reviewed });
                        }}
                        aria-label={
                          tx.reviewed
                            ? `Mark ${tx.title} unreviewed`
                            : `Review ${tx.title}`
                        }
                        className={`px-2.5 py-1.5 rounded-lg text-xs font-medium border cursor-pointer transition-colors ${
                          tx.reviewed
                            ? 'border-emerald-400/40 text-emerald-300 bg-emerald-500/10'
                            : 'border-[var(--border-subtle)] text-[var(--text-secondary)] hover:border-[var(--accent-primary)]'
                        }`}
                      >
                        <span className="inline-flex items-center gap-1">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          <span>{tx.reviewed ? 'Reviewed' : 'Review'}</span>
                        </span>
                      </button>

                      <button
                        type="button"
                        onClick={() => startEdit(tx)}
                        aria-label={`Edit ${tx.title}`}
                        className="p-1.5 rounded-lg border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] cursor-pointer"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          soundEngine.playSfx('click');
                          onDeleteTransaction(tx.id);
                        }}
                        aria-label={`Delete ${tx.title}`}
                        className="p-1.5 rounded-lg border border-[var(--border-subtle)] text-rose-400 hover:border-rose-400 cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </ModularRoomFrame>
  );
}
