export type ThemeId = 'neon-cyberpunk' | 'fantasy-tech' | 'underground-city';

export type FlexiFiMode = 'lock' | 'balanced' | 'flex' | 'hardcore';

export type DestinationId =
  | 'plaza'
  | 'dashboard'
  | 'battle'
  | 'economy'
  | 'archive'
  | 'simulator'
  | 'vault'
  | 'avatar'
  | 'settings';

export type ExpenseCategory =
  | 'Groceries & Staples'
  | 'Healthcare'
  | 'Commute & Travel'
  | 'Dining & Delivery'
  | 'Shopping & Gear'
  | 'Impulse & Digital'
  | 'Entertainment & Misc';

export interface Transaction {
  id: string;
  title: string;
  amount: number;
  category: ExpenseCategory;
  date: string; // YYYY-MM-DD
  isEssential: boolean;
  note?: string;
  reviewed?: boolean;
}

export type CategoryBudgets = Record<ExpenseCategory, number>;

export type BossId =
  | 'hunger-monster'
  | 'shopping-goblin'
  | 'impulse-phantom'
  | 'patience-phantom';

export type CompanionAbility =
  | 'Aura Blast'
  | 'Insight Wave'
  | 'Time Pulse'
  | 'Guardian Shield';

export type QuestLifecycleStatus =
  | 'available'
  | 'accepted'
  | 'in_progress'
  | 'completed'
  | 'claimed';

export type QuestCategory = 'Boss' | 'Daily' | 'Weekly' | 'Milestone';

export type MissionEvaluationRule =
  | { type: 'review_category'; category: ExpenseCategory; minReviewed: number }
  | { type: 'set_budget_cap'; category: ExpenseCategory; maxBudget: number }
  | { type: 'log_or_protect_entries'; category: ExpenseCategory; minCount: number }
  | { type: 'stay_within_budget'; category: ExpenseCategory }
  | { type: 'wait_watchlist_count'; minCount: number }
  | { type: 'skipped_impulse_count'; minCount: number }
  | { type: 'essential_protected_count'; minCount: number }
  | { type: 'total_transactions'; minCount: number };

export interface BossMission {
  id: string;
  bossId: BossId;
  order: 1 | 2 | 3 | 4;
  title: string;
  description: string;
  criteriaText: string;
  damage: number;
  baseTokens: number;
  ability: CompanionAbility;
  status: QuestLifecycleStatus;
  rule: MissionEvaluationRule;
}

export interface BossState {
  id: BossId;
  name: string;
  subtitle: string;
  domain: string;
  sizeLabel: 'Giant' | 'Small' | 'Medium' | 'Tall';
  accentColor: string;
  secondaryColor: string;
  maxHp: number;
  currentHp: number;
  status: 'active' | 'pacified';
  trophyTitle: string;
  missions: BossMission[];
}

export interface SideQuest {
  id: string;
  title: string;
  description: string;
  criteriaText: string;
  category: Exclude<QuestCategory, 'Boss'>;
  bossId?: BossId;
  ability: CompanionAbility;
  baseTokens: number;
  deadlineLabel: string;
  status: QuestLifecycleStatus;
  rule: MissionEvaluationRule;
  repeatableWeekly?: boolean;
}

export type ExplorerTier = 'Bronze' | 'Silver' | 'Gold' | 'Platinum';

export interface RewardLedgerEntry {
  id: string;
  title: string;
  deltaTokens: number; // positive = earned, negative = spent
  kind: 'quest' | 'boss' | 'purchase' | 'bonus';
  date: string;
  multiplierUsed?: number;
}

export interface VaultUnlockItem {
  id: string;
  name: string;
  category: 'Avatar Accessory' | 'Avatar Aura' | 'Companion Accessory' | 'Companion Aura';
  cost: number;
  valueKey: string;
  description: string;
  unlocked: boolean;
}

export interface WatchlistItem {
  id: string;
  title: string;
  amount: number;
  category: ExpenseCategory;
  createdDate: string;
  daysRemaining: number;
  status: 'waiting' | 'skipped' | 'bought';
}

export interface SavingsGoal {
  title: string;
  targetAmount: number;
  currentSaved: number;
  monthlyContribution: number;
}

export type AvatarPose =
  | 'idle'
  | 'walking'
  | 'running'
  | 'victory'
  | 'surprise'
  | 'thinking'
  | 'celebration';

export type CompanionMood =
  | 'idle'
  | 'moving'
  | 'channeling'
  | 'attacking'
  | 'happy'
  | 'alert'
  | 'thinking';

export interface AvatarConfig {
  name: string;
  template: 'vanguard' | 'scholar' | 'phantom';
  hairStyle: 'spiky' | 'sleek' | 'bob';
  hairColor: string;
  outfitColor: string;
  skinTone: string;
  accessory: 'none' | 'visor' | 'headset' | 'crown';
  auraEffect: 'none' | 'pulse-ring' | 'starlight' | 'orbit-shards';
}

export interface CompanionConfig {
  name: string;
  bodyColor: string;
  eyeColor: string;
  auraEffect: 'none' | 'halo' | 'sparkles' | 'prism';
  accessory: 'none' | 'mini-visor' | 'star-crown' | 'ribbon';
}

export interface AudioSettings {
  musicVolume: number; // 0..1
  ambientVolume: number; // 0..1
  sfxVolume: number; // 0..1
  muted: boolean;
}

export interface FinancialTrait {
  key: 'foodDiscipline' | 'impulseControl' | 'planningClarity' | 'patienceIndex';
  label: string;
  score: number; // 0..100
  bossName: string;
  explanation: string;
}

export interface FinancialDnaReport {
  archetype: string;
  archetypeSummary: string;
  traits: FinancialTrait[];
  essentialSharePercent: number;
  discretionarySpend: number;
  essentialSpend: number;
  insights: string[];
  suggestedMissionIds: string[];
  microLessons?: string[];
  modeSummary?: string;
}

export interface DecisionLabResult {
  buyNow: {
    remainingCategoryBudget: number;
    exceedsBudget: boolean;
    overrunAmount: number;
    goalDelayDays: number;
    summary: string;
  };
  wait7Days: {
    coolingOffDays: number;
    potentialSavings: number;
    patienceGainLabel: string;
    summary: string;
  };
  saveTowardsGoal: {
    newSavedTotal: number;
    goalCompletionPercent: number;
    daysAccelerated: number;
    summary: string;
  };
  essentialProtected?: boolean;
  contextualTip?: string;
}

export interface StoryChapter {
  id: string;
  numberLabel: string;
  title: string;
  summary: string;
  unlockedByDefault?: boolean;
  requiredPacifiedBosses: number;
}

export interface AuraRupeeState {
  theme: ThemeId;
  reducedMotion: boolean;
  flexiFiMode: FlexiFiMode;
  monthlyIncome: number;
  transactions: Transaction[];
  budgets: CategoryBudgets;
  savingsGoal: SavingsGoal;
  watchlist: WatchlistItem[];
  bosses: BossState[];
  sideQuests: SideQuest[];
  flexTokens: number;
  rewardLedger: RewardLedgerEntry[];
  vaultItems: VaultUnlockItem[];
  avatar: AvatarConfig;
  companion: CompanionConfig;
  audio: AudioSettings;
  essentialProtectionStrict: boolean;
}
