import type {
  AuraRupeeState,
  BossId,
  DecisionLabResult,
  ExpenseCategory,
  FinancialDnaReport,
  SavingsGoal,
  Transaction,
  CategoryBudgets,
} from '../types/aurarupee';

export interface WorldBundleResponse {
  userId: number;
  state: AuraRupeeState;
  dna: FinancialDnaReport;
}

export interface BossMissionClaimResponse extends WorldBundleResponse {
  earnedTokens: number;
  bonusTokens: number;
  justPacified: boolean;
}

export interface SideQuestClaimResponse extends WorldBundleResponse {
  earnedTokens: number;
}

export interface AiCoachResponse {
  advice: string;
  source: string;
  archetype: string;
  modeSummary: string;
  microLessons: string[];
  suggestedMissionIds: string[];
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
const DEFAULT_USER_ID = '1';

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has('X-User-Id')) {
    headers.set('X-User-Id', DEFAULT_USER_ID);
  }
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });
  if (!response.ok) {
    const text = await response.text().catch(() => '');
    throw new Error(text || `HTTP ${response.status}`);
  }
  return (await response.json()) as T;
}

export function fetchWorldBundle(): Promise<WorldBundleResponse> {
  return requestJson<WorldBundleResponse>('/api/v1/world/state');
}

export function saveWorldState(state: AuraRupeeState): Promise<WorldBundleResponse> {
  return requestJson<WorldBundleResponse>('/api/v1/world/state', {
    method: 'PUT',
    body: JSON.stringify({ state }),
  });
}

export function resetWorldState(): Promise<WorldBundleResponse> {
  return requestJson<WorldBundleResponse>('/api/v1/world/reset', {
    method: 'POST',
  });
}

export function claimBossMissionApi(
  bossId: BossId,
  missionId: string
): Promise<BossMissionClaimResponse> {
  return requestJson<BossMissionClaimResponse>(
    `/api/v1/world/boss-missions/${encodeURIComponent(bossId)}/${encodeURIComponent(missionId)}/claim`,
    { method: 'POST' }
  );
}

export function claimSideQuestApi(questId: string): Promise<SideQuestClaimResponse> {
  return requestJson<SideQuestClaimResponse>(
    `/api/v1/world/side-quests/${encodeURIComponent(questId)}/claim`,
    { method: 'POST' }
  );
}

export function unlockVaultItemApi(itemId: string): Promise<WorldBundleResponse> {
  return requestJson<WorldBundleResponse>(
    `/api/v1/world/vault/${encodeURIComponent(itemId)}/unlock`,
    { method: 'POST' }
  );
}

export function simulateDecisionApi(params: {
  title: string;
  amount: number;
  category: ExpenseCategory;
  transactions: Transaction[];
  budgets: CategoryBudgets;
  savingsGoal: SavingsGoal;
  flexiFiMode: AuraRupeeState['flexiFiMode'];
}): Promise<DecisionLabResult> {
  return requestJson<DecisionLabResult>('/api/v1/ai/simulate-decision', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export function fetchAiCoachAdvice(
  question?: string,
  state?: Partial<AuraRupeeState>
): Promise<AiCoachResponse> {
  return requestJson<AiCoachResponse>('/api/v1/ai/coach', {
    method: 'POST',
    body: JSON.stringify({ question: question || null, state }),
  });
}
