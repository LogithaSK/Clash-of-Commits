import type {
  BossId,
  BossMission,
  BossState,
  CategoryBudgets,
  DecisionLabResult,
  ExpenseCategory,
  ExplorerTier,
  FinancialDnaReport,
  FlexiFiMode,
  MissionEvaluationRule,
  SavingsGoal,
  SideQuest,
  Transaction,
  WatchlistItem,
} from '../types/aurarupee';

export const DEFAULT_ESSENTIAL_CATEGORIES: readonly ExpenseCategory[] = [
  'Groceries & Staples',
  'Healthcare',
  'Commute & Travel',
] as const;

export const ALL_CATEGORIES: readonly ExpenseCategory[] = [
  'Groceries & Staples',
  'Dining & Delivery',
  'Healthcare',
  'Commute & Travel',
  'Shopping & Gear',
  'Impulse & Digital',
  'Entertainment & Misc',
] as const;

export const FLEXIFI_MULTIPLIERS: Record<FlexiFiMode, number> = {
  lock: 2.0,
  balanced: 1.0,
  flex: 0.6,
  hardcore: 0.3,
};

export const FLEXIFI_LABELS: Record<
  FlexiFiMode,
  { name: string; multiplier: number; description: string }
> = {
  lock: {
    name: 'Lock',
    multiplier: 2.0,
    description: 'Strict budget guardrails with maximum token yield (×2.0).',
  },
  balanced: {
    name: 'Balanced',
    multiplier: 1.0,
    description: 'Steady everyday pacing with standard quest rewards (×1.0).',
  },
  flex: {
    name: 'Flex',
    multiplier: 0.6,
    description: 'Relaxed limits for variable weeks with ×0.6 token yield.',
  },
  hardcore: {
    name: 'Hardcore',
    multiplier: 0.3,
    description: 'Low-reward endurance discipline mode with ×0.3 token yield.',
  },
};

export const TIER_THRESHOLDS: Array<{ tier: ExplorerTier; minTokens: number; nextAt: number | null }> = [
  { tier: 'Bronze', minTokens: 0, nextAt: 300 },
  { tier: 'Silver', minTokens: 300, nextAt: 800 },
  { tier: 'Gold', minTokens: 800, nextAt: 1500 },
  { tier: 'Platinum', minTokens: 1500, nextAt: null },
];

export function isCategoryEssentialByDefault(category: ExpenseCategory): boolean {
  return DEFAULT_ESSENTIAL_CATEGORIES.includes(category);
}

export function isTransactionEssential(tx: Transaction): boolean {
  return tx.isEssential || isCategoryEssentialByDefault(tx.category);
}

export function getFlexiFiMultiplier(mode: FlexiFiMode): number {
  return FLEXIFI_MULTIPLIERS[mode];
}

export function calculateQuestTokenReward(baseTokens: number, mode: FlexiFiMode): number {
  return Math.max(1, Math.round(baseTokens * FLEXIFI_MULTIPLIERS[mode]));
}

export function getExplorerTier(flexTokens: number): {
  tier: ExplorerTier;
  nextTier: ExplorerTier | null;
  tokensToNext: number;
  progressPercent: number;
} {
  const safeTokens = Math.max(0, flexTokens);
  if (safeTokens >= 1500) {
    return {
      tier: 'Platinum',
      nextTier: null,
      tokensToNext: 0,
      progressPercent: 100,
    };
  }
  if (safeTokens >= 800) {
    return {
      tier: 'Gold',
      nextTier: 'Platinum',
      tokensToNext: 1500 - safeTokens,
      progressPercent: Math.round(((safeTokens - 800) / (1500 - 800)) * 100),
    };
  }
  if (safeTokens >= 300) {
    return {
      tier: 'Silver',
      nextTier: 'Gold',
      tokensToNext: 800 - safeTokens,
      progressPercent: Math.round(((safeTokens - 300) / (800 - 300)) * 100),
    };
  }
  return {
    tier: 'Bronze',
    nextTier: 'Silver',
    tokensToNext: 300 - safeTokens,
    progressPercent: Math.round((safeTokens / 300) * 100),
  };
}

export function getCategorySpending(
  transactions: Transaction[],
  options?: { excludeEssential?: boolean }
): Record<ExpenseCategory, number> {
  const totals: Record<ExpenseCategory, number> = {
    'Groceries & Staples': 0,
    Healthcare: 0,
    'Commute & Travel': 0,
    'Dining & Delivery': 0,
    'Shopping & Gear': 0,
    'Impulse & Digital': 0,
    'Entertainment & Misc': 0,
  };

  for (const tx of transactions) {
    if (options?.excludeEssential && isTransactionEssential(tx)) {
      continue;
    }
    totals[tx.category] = (totals[tx.category] ?? 0) + tx.amount;
  }
  return totals;
}

export function getTotalSpending(transactions: Transaction[]): {
  total: number;
  essential: number;
  discretionary: number;
} {
  let essential = 0;
  let discretionary = 0;
  for (const tx of transactions) {
    if (isTransactionEssential(tx)) {
      essential += tx.amount;
    } else {
      discretionary += tx.amount;
    }
  }
  return {
    total: essential + discretionary,
    essential,
    discretionary,
  };
}

export function evaluateRuleProgress(
  rule: MissionEvaluationRule,
  ctx: {
    transactions: Transaction[];
    budgets: CategoryBudgets;
    watchlist: WatchlistItem[];
  }
): { current: number; target: number; met: boolean; summary: string } {
  switch (rule.type) {
    case 'review_category': {
      const matching = ctx.transactions.filter(
        (tx) => tx.category === rule.category && tx.reviewed
      ).length;
      return {
        current: Math.min(matching, rule.minReviewed),
        target: rule.minReviewed,
        met: matching >= rule.minReviewed,
        summary: `${Math.min(matching, rule.minReviewed)}/${rule.minReviewed} ${rule.category} entries reviewed`,
      };
    }
    case 'set_budget_cap': {
      const budget = ctx.budgets[rule.category] ?? 0;
      const met = budget > 0 && budget <= rule.maxBudget;
      return {
        current: met ? 1 : 0,
        target: 1,
        met,
        summary: met
          ? `Budget set at ₹${budget.toLocaleString('en-IN')} (cap ≤ ₹${rule.maxBudget.toLocaleString('en-IN')})`
          : `Set ${rule.category} budget ≤ ₹${rule.maxBudget.toLocaleString('en-IN')} (now ₹${budget.toLocaleString('en-IN')})`,
      };
    }
    case 'log_or_protect_entries': {
      const count = ctx.transactions.filter((tx) => tx.category === rule.category).length;
      return {
        current: Math.min(count, rule.minCount),
        target: rule.minCount,
        met: count >= rule.minCount,
        summary: `${Math.min(count, rule.minCount)}/${rule.minCount} ${rule.category} entries tracked`,
      };
    }
    case 'stay_within_budget': {
      // Essential expenses never penalise boss budget evaluations
      const discretionarySpend = ctx.transactions
        .filter((tx) => tx.category === rule.category && !isTransactionEssential(tx))
        .reduce((sum, tx) => sum + tx.amount, 0);
      const budget = ctx.budgets[rule.category] ?? 0;
      const met = budget > 0 && discretionarySpend <= budget;
      return {
        current: met ? 1 : 0,
        target: 1,
        met,
        summary: met
          ? `Within ₹${budget.toLocaleString('en-IN')} cap (₹${discretionarySpend.toLocaleString('en-IN')} non-essential)`
          : `₹${discretionarySpend.toLocaleString('en-IN')} spent vs ₹${budget.toLocaleString('en-IN')} budget`,
      };
    }
    case 'wait_watchlist_count': {
      const count = ctx.watchlist.length;
      return {
        current: Math.min(count, rule.minCount),
        target: rule.minCount,
        met: count >= rule.minCount,
        summary: `${Math.min(count, rule.minCount)}/${rule.minCount} items placed on 7-day Watchlist`,
      };
    }
    case 'skipped_impulse_count': {
      const count = ctx.watchlist.filter((w) => w.status === 'skipped').length;
      return {
        current: Math.min(count, rule.minCount),
        target: rule.minCount,
        met: count >= rule.minCount,
        summary: `${Math.min(count, rule.minCount)}/${rule.minCount} impulse buys skipped after cooling off`,
      };
    }
    case 'essential_protected_count': {
      const count = ctx.transactions.filter((tx) => isTransactionEssential(tx)).length;
      return {
        current: Math.min(count, rule.minCount),
        target: rule.minCount,
        met: count >= rule.minCount,
        summary: `${Math.min(count, rule.minCount)}/${rule.minCount} essential expenses protected`,
      };
    }
    case 'total_transactions': {
      const count = ctx.transactions.length;
      return {
        current: Math.min(count, rule.minCount),
        target: rule.minCount,
        met: count >= rule.minCount,
        summary: `${Math.min(count, rule.minCount)}/${rule.minCount} transactions logged`,
      };
    }
  }
}

export function canAcceptBossMission(boss: BossState, missionId: string): boolean {
  const sorted = [...boss.missions].sort((a, b) => a.order - b.order);
  const idx = sorted.findIndex((m) => m.id === missionId);
  if (idx === -1) return false;
  const target = sorted[idx];
  if (target.status !== 'available') return false;
  if (idx === 0) return true;
  return sorted[idx - 1].status === 'claimed';
}

export function isMissionUnlocked(boss: BossState, mission: BossMission): boolean {
  if (mission.order === 1) return true;
  const prev = boss.missions.find((m) => m.order === mission.order - 1);
  return prev ? prev.status === 'claimed' : false;
}

export function getEffectiveMissionStatus(
  mission: BossMission,
  boss: BossState,
  ctx: {
    transactions: Transaction[];
    budgets: CategoryBudgets;
    watchlist: WatchlistItem[];
  }
): BossMission['status'] {
  if (mission.status === 'claimed') return 'claimed';
  if (!isMissionUnlocked(boss, mission)) return 'available';
  if (mission.status === 'available') return 'available';
  const progress = evaluateRuleProgress(mission.rule, ctx);
  if (progress.met) return 'completed';
  return 'in_progress';
}

export function getEffectiveSideQuestStatus(
  quest: SideQuest,
  ctx: {
    transactions: Transaction[];
    budgets: CategoryBudgets;
    watchlist: WatchlistItem[];
  }
): SideQuest['status'] {
  if (quest.status === 'claimed') return 'claimed';
  if (quest.status === 'available') return 'available';
  const progress = evaluateRuleProgress(quest.rule, ctx);
  return progress.met ? 'completed' : 'in_progress';
}

export function applyBossMissionDamage(boss: BossState, missionId: string): {
  updatedBoss: BossState;
  damageDealt: number;
  justPacified: boolean;
} {
  const mission = boss.missions.find((m) => m.id === missionId);
  if (!mission || mission.status === 'claimed') {
    return { updatedBoss: boss, damageDealt: 0, justPacified: false };
  }
  const nextHp = Math.max(0, boss.currentHp - mission.damage);
  const justPacified = boss.status !== 'pacified' && nextHp === 0;
  const updatedBoss: BossState = {
    ...boss,
    currentHp: nextHp,
    status: nextHp === 0 ? 'pacified' : 'active',
    missions: boss.missions.map((m) =>
      m.id === missionId ? { ...m, status: 'claimed' } : m
    ),
  };
  return { updatedBoss, damageDealt: mission.damage, justPacified };
}

export function computeFinancialDna(params: {
  monthlyIncome: number;
  transactions: Transaction[];
  budgets: CategoryBudgets;
  watchlist: WatchlistItem[];
  bosses: BossState[];
}): FinancialDnaReport {
  const { monthlyIncome, transactions, budgets, watchlist, bosses } = params;
  const totals = getTotalSpending(transactions);
  const catSpend = getCategorySpending(transactions, { excludeEssential: true });

  // 1. Food Discipline (Hunger Monster)
  const diningSpend = catSpend['Dining & Delivery'] ?? 0;
  const diningBudget = Math.max(1, budgets['Dining & Delivery'] ?? 2500);
  const diningRatio = diningSpend / diningBudget;
  const foodDiscipline = Math.round(Math.max(15, Math.min(98, 100 - Math.max(0, diningRatio - 0.35) * 65)));

  // 2. Impulse Control (Shopping Goblin + Impulse Phantom)
  const impulseSpend = (catSpend['Shopping & Gear'] ?? 0) + (catSpend['Impulse & Digital'] ?? 0);
  const impulseBudget = Math.max(1, (budgets['Shopping & Gear'] ?? 2500) + (budgets['Impulse & Digital'] ?? 1500));
  const impulseRatio = impulseSpend / impulseBudget;
  const skippedCount = watchlist.filter((w) => w.status === 'skipped').length;
  const impulseControl = Math.round(
    Math.max(15, Math.min(98, 95 - Math.max(0, impulseRatio - 0.3) * 60 + skippedCount * 6))
  );

  // 3. Planning Clarity (Reviewed % + active budgets + savings ratio)
  const reviewedCount = transactions.filter((t) => t.reviewed).length;
  const reviewedShare = transactions.length > 0 ? reviewedCount / transactions.length : 0.5;
  const activeBudgetsCount = ALL_CATEGORIES.filter((c) => (budgets[c] ?? 0) > 0).length;
  const incomeBuffer = monthlyIncome > 0 ? Math.max(0, (monthlyIncome - totals.total) / monthlyIncome) : 0.2;
  const planningClarity = Math.round(
    Math.max(20, Math.min(98, reviewedShare * 45 + (activeBudgetsCount / ALL_CATEGORIES.length) * 35 + incomeBuffer * 30))
  );

  // 4. Patience Index (Patience Phantom — Watchlist usage & skipped vs bought)
  const waitingOrSkipped = watchlist.filter((w) => w.status === 'waiting' || w.status === 'skipped').length;
  const boughtFromWatchlist = watchlist.filter((w) => w.status === 'bought').length;
  const entertainmentRatio = (catSpend['Entertainment & Misc'] ?? 0) / Math.max(1, budgets['Entertainment & Misc'] ?? 1500);
  const patienceIndex = Math.round(
    Math.max(20, Math.min(98, 52 + waitingOrSkipped * 12 - boughtFromWatchlist * 10 - Math.max(0, entertainmentRatio - 0.8) * 25))
  );

  const traits: FinancialDnaReport['traits'] = [
    {
      key: 'foodDiscipline',
      label: 'Food Discipline',
      score: foodDiscipline,
      bossName: 'Hunger Monster',
      explanation: `Dining & delivery is ₹${diningSpend.toLocaleString('en-IN')} against your ₹${diningBudget.toLocaleString('en-IN')} cap (essential groceries excluded).`,
    },
    {
      key: 'impulseControl',
      label: 'Impulse Control',
      score: impulseControl,
      bossName: 'Shopping Goblin',
      explanation: `Discretionary gear & digital spend is ₹${impulseSpend.toLocaleString('en-IN')} of ₹${impulseBudget.toLocaleString('en-IN')} combined budget (+${skippedCount} skipped impulse buys).`,
    },
    {
      key: 'planningClarity',
      label: 'Planning Clarity',
      score: planningClarity,
      bossName: 'Impulse Phantom',
      explanation: `${reviewedCount}/${transactions.length} transactions reviewed and ${activeBudgetsCount}/${ALL_CATEGORIES.length} category budgets configured.`,
    },
    {
      key: 'patienceIndex',
      label: 'Patience Index',
      score: patienceIndex,
      bossName: 'Patience Phantom',
      explanation: `${waitingOrSkipped} active/skipped cooling-off evaluations in Future Simulator (${boughtFromWatchlist} purchased early).`,
    },
  ];

  const avg = (foodDiscipline + impulseControl + planningClarity + patienceIndex) / 4;
  let archetype = 'Mindful Navigator';
  let archetypeSummary =
    'You balance practical essentials with steady awareness of discretionary leaks.';

  if (avg >= 78 && planningClarity >= 75) {
    archetype = 'Tactical Saver';
    archetypeSummary =
      'High budget clarity and disciplined discretionary restraint keep your Aura reserves climbing.';
  } else if (patienceIndex >= 72 && impulseControl >= 70) {
    archetype = 'Balanced Strategist';
    archetypeSummary =
      'You pause before discretionary purchases and protect essential needs reliably.';
  } else if (avg < 58) {
    archetype = 'Spontaneous Explorer';
    archetypeSummary =
      'Unplanned dining or quick impulse purchases are pulling energy from your savings goals—short missions can quickly reverse this.';
  }

  const essentialSharePercent =
    totals.total > 0 ? Math.round((totals.essential / totals.total) * 100) : 0;

  const insights: string[] = [];
  if (diningSpend > diningBudget * 0.8) {
    insights.push(
      `Dining & Delivery has reached ${Math.round((diningSpend / diningBudget) * 100)}% of its ₹${diningBudget.toLocaleString('en-IN')} budget. Review entries with Hunger Monster missions.`
    );
  } else {
    insights.push(
      `Essential expenses (${essentialSharePercent}% of total spend) are shielded by Essential Protection and never penalise boss challenges.`
    );
  }

  if (waitingOrSkipped === 0) {
    insights.push(
      'Run a potential purchase through the Future Simulator (7-Day Wait) to strengthen your Patience Index.'
    );
  } else {
    insights.push(
      `You have ${waitingOrSkipped} cooling-off item${waitingOrSkipped > 1 ? 's' : ''} tracked in Future Simulator, reducing impulse drift.`
    );
  }

  if (reviewedCount < transactions.length) {
    insights.push(
      `${transactions.length - reviewedCount} transaction${transactions.length - reviewedCount > 1 ? 's' : ''} still need review in Economy Terminal.`
    );
  }

  // Suggest top 2 lowest-scoring boss lines that aren't pacified yet
  const traitToBoss: Record<FinancialDnaReport['traits'][number]['key'], BossId> = {
    foodDiscipline: 'hunger-monster',
    impulseControl: 'shopping-goblin',
    planningClarity: 'impulse-phantom',
    patienceIndex: 'patience-phantom',
  };

  const suggestedMissionIds: string[] = [];
  const sortedTraits = [...traits].sort((a, b) => a.score - b.score);
  for (const t of sortedTraits) {
    const boss = bosses.find((b) => b.id === traitToBoss[t.key]);
    if (!boss || boss.status === 'pacified') continue;
    const nextMission = boss.missions
      .slice()
      .sort((a, b) => a.order - b.order)
      .find((m) => m.status !== 'claimed');
    if (nextMission) {
      suggestedMissionIds.push(nextMission.id);
    }
    if (suggestedMissionIds.length >= 2) break;
  }

  return {
    archetype,
    archetypeSummary,
    traits,
    essentialSharePercent,
    discretionarySpend: totals.discretionary,
    essentialSpend: totals.essential,
    insights,
    suggestedMissionIds,
  };
}

export function evaluateDecisionLabPurchase(params: {
  title: string;
  amount: number;
  category: ExpenseCategory;
  transactions: Transaction[];
  budgets: CategoryBudgets;
  savingsGoal: SavingsGoal;
}): DecisionLabResult {
  const { title, amount, category, transactions, budgets, savingsGoal } = params;
  const safeAmount = Math.max(0, amount);
  const currentCatSpend = transactions
    .filter((tx) => tx.category === category && !isTransactionEssential(tx))
    .reduce((sum, tx) => sum + tx.amount, 0);
  const budgetCap = budgets[category] ?? 0;
  const remainingBefore = budgetCap - currentCatSpend;
  const remainingAfter = remainingBefore - safeAmount;
  const exceedsBudget = budgetCap > 0 ? remainingAfter < 0 : false;
  const overrunAmount = exceedsBudget ? Math.abs(remainingAfter) : 0;

  const dailySavingRate = Math.max(1, savingsGoal.monthlyContribution / 30);
  const goalDelayDays = Math.round(safeAmount / dailySavingRate);
  const newSavedTotal = savingsGoal.currentSaved + safeAmount;
  const goalCompletionPercent =
    savingsGoal.targetAmount > 0
      ? Math.min(100, Math.round((newSavedTotal / savingsGoal.targetAmount) * 100))
      : 100;

  return {
    buyNow: {
      remainingCategoryBudget: remainingAfter,
      exceedsBudget,
      overrunAmount,
      goalDelayDays,
      summary: exceedsBudget
        ? `Buying "${title}" pushes ${category} ₹${overrunAmount.toLocaleString('en-IN')} over its ₹${budgetCap.toLocaleString('en-IN')} budget and delays "${savingsGoal.title}" by ~${goalDelayDays} days.`
        : `Leaves ₹${remainingAfter.toLocaleString('en-IN')} in ${category} budget and shifts "${savingsGoal.title}" back by ~${goalDelayDays} days.`,
    },
    wait7Days: {
      coolingOffDays: 7,
      potentialSavings: safeAmount,
      patienceGainLabel: 'Advances Patience Phantom progress',
      summary: `Adding "${title}" to the 7-day Watchlist preserves ₹${safeAmount.toLocaleString('en-IN')} immediately and tests whether the urge lasts.`,
    },
    saveTowardsGoal: {
      newSavedTotal,
      goalCompletionPercent,
      daysAccelerated: goalDelayDays,
      summary: `Redirecting ₹${safeAmount.toLocaleString('en-IN')} brings "${savingsGoal.title}" to ${goalCompletionPercent}% (₹${newSavedTotal.toLocaleString('en-IN')} / ₹${savingsGoal.targetAmount.toLocaleString('en-IN')}) and saves ~${goalDelayDays} days.`,
    },
  };
}
