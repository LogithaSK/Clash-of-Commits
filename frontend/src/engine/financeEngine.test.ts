import test from 'node:test';
import assert from 'node:assert/strict';
import {
  applyBossMissionDamage,
  calculateQuestTokenReward,
  canAcceptBossMission,
  computeFinancialDna,
  evaluateDecisionLabPurchase,
  evaluateRuleProgress,
  getExplorerTier,
  getFlexiFiMultiplier,
  isTransactionEssential,
} from './financeEngine';
import { createInitialState } from '../data/seedData';

test('FlexiFi multipliers preserve exact required values', () => {
  assert.equal(getFlexiFiMultiplier('lock'), 2.0);
  assert.equal(getFlexiFiMultiplier('balanced'), 1.0);
  assert.equal(getFlexiFiMultiplier('flex'), 0.6);
  assert.equal(getFlexiFiMultiplier('hardcore'), 0.3);

  assert.equal(calculateQuestTokenReward(100, 'lock'), 200);
  assert.equal(calculateQuestTokenReward(100, 'balanced'), 100);
  assert.equal(calculateQuestTokenReward(100, 'flex'), 60);
  assert.equal(calculateQuestTokenReward(100, 'hardcore'), 30);
});

test('Explorer tier scales cleanly from current Flex Token balance', () => {
  assert.equal(getExplorerTier(0).tier, 'Bronze');
  assert.equal(getExplorerTier(299).tier, 'Bronze');
  assert.equal(getExplorerTier(300).tier, 'Silver');
  assert.equal(getExplorerTier(800).tier, 'Gold');
  assert.equal(getExplorerTier(1500).tier, 'Platinum');
});

test('Essential expense protection shields groceries, healthcare, travel and overrides', () => {
  const state = createInitialState();
  const groceryTx = state.transactions.find((t) => t.category === 'Groceries & Staples')!;
  const diningTx = state.transactions.find((t) => t.category === 'Dining & Delivery')!;

  assert.equal(isTransactionEssential(groceryTx), true);
  assert.equal(isTransactionEssential(diningTx), false);

  // Marking a dining item as essential protects it from budget penalties
  const protectedDining = { ...diningTx, isEssential: true };
  assert.equal(isTransactionEssential(protectedDining), true);

  const stayRule = { type: 'stay_within_budget' as const, category: 'Dining & Delivery' as const };
  const result = evaluateRuleProgress(stayRule, {
    transactions: [
      { ...diningTx, amount: 5000, isEssential: true },
      { ...diningTx, id: 'd2', amount: 1200, isEssential: false },
    ],
    budgets: { ...state.budgets, 'Dining & Delivery': 1500 },
    watchlist: state.watchlist,
  });
  assert.equal(result.met, true);
});

test('Sequential boss mission unlocking and HP reduction work deterministically', () => {
  const state = createInitialState();
  const impulseBoss = state.bosses.find((b) => b.id === 'impulse-phantom')!;

  assert.equal(canAcceptBossMission(impulseBoss, 'ip-1'), true);
  assert.equal(canAcceptBossMission(impulseBoss, 'ip-2'), false);

  const { updatedBoss, damageDealt, justPacified } = applyBossMissionDamage(impulseBoss, 'ip-1');
  assert.equal(damageDealt, 20);
  assert.equal(updatedBoss.currentHp, 80);
  assert.equal(justPacified, false);
  assert.equal(canAcceptBossMission(updatedBoss, 'ip-2'), true);

  // Completing all 4 missions pacifies the boss cleanly at 0 HP
  const step2 = applyBossMissionDamage(updatedBoss, 'ip-2').updatedBoss;
  const step3 = applyBossMissionDamage(step2, 'ip-3').updatedBoss;
  const step4 = applyBossMissionDamage(step3, 'ip-4');
  assert.equal(step4.updatedBoss.currentHp, 0);
  assert.equal(step4.updatedBoss.status, 'pacified');
  assert.equal(step4.justPacified, true);
});

test('Financial DNA and Decision Lab calculations produce transparent outputs', () => {
  const state = createInitialState();
  const dna = computeFinancialDna({
    monthlyIncome: state.monthlyIncome,
    transactions: state.transactions,
    budgets: state.budgets,
    watchlist: state.watchlist,
    bosses: state.bosses,
  });

  assert.equal(dna.traits.length, 4);
  assert.ok(dna.essentialSpend > 0);
  assert.ok(dna.insights.length > 0);

  const lab = evaluateDecisionLabPurchase({
    title: 'Noise-Cancelling Headphones',
    amount: 3500,
    category: 'Shopping & Gear',
    transactions: state.transactions,
    budgets: state.budgets,
    savingsGoal: state.savingsGoal,
  });
  assert.equal(lab.buyNow.exceedsBudget, true);
  assert.ok(lab.buyNow.overrunAmount > 0);
  assert.equal(lab.wait7Days.potentialSavings, 3500);
  assert.ok(lab.saveTowardsGoal.goalCompletionPercent > 45);
});
