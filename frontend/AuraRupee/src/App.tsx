import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'motion/react';
import type {
  AudioSettings,
  AuraRupeeState,
  AvatarConfig,
  BossId,
  CategoryBudgets,
  CompanionConfig,
  DestinationId,
  FinancialDnaReport,
  FlexiFiMode,
  SavingsGoal,
  ThemeId,
  Transaction,
  VaultUnlockItem,
  WatchlistItem,
} from './types/aurarupee';
import {
  claimBossMissionApi,
  claimSideQuestApi,
  fetchWorldBundle,
  resetWorldState,
  saveWorldState,
  unlockVaultItemApi,
} from './api/client';
import { createInitialState } from './data/seedData';
import {
  applyBossMissionDamage,
  calculateQuestTokenReward,
  computeFinancialDna,
  getExplorerTier,
} from './engine/financeEngine';
import { soundEngine } from './audio/soundEngine';
import { useWorldStore } from './store/worldStore';
import { TitleScreen } from './components/world/TitleScreen';
import { AuraNexusPlaza } from './components/world/AuraNexusPlaza';
import { HudOverlay } from './components/world/HudOverlay';

const AuraNexus3DWorld = lazy(() =>
  import('./world/AuraNexus3DWorld').then((m) => ({ default: m.AuraNexus3DWorld }))
);
import {
  CinematicTransitionOverlay,
  DESTINATION_TITLES,
  type CinematicPulse,
} from './components/world/CinematicTransitionOverlay';
import { DashboardRoom } from './components/rooms/DashboardRoom';
import { BattleArenaRoom } from './components/rooms/BattleArenaRoom';
import { EconomyTerminalRoom } from './components/rooms/EconomyTerminalRoom';
import { MindArchiveRoom } from './components/rooms/MindArchiveRoom';
import { FutureSimulatorRoom } from './components/rooms/FutureSimulatorRoom';
import { AchievementVaultRoom } from './components/rooms/AchievementVaultRoom';
import { AvatarStudioRoom } from './components/rooms/AvatarStudioRoom';
import { SettingsRoom } from './components/rooms/SettingsRoom';

const STORAGE_KEY = 'aurarupee_state_v1';
const THEME_ORDER: ThemeId[] = ['neon-cyberpunk', 'fantasy-tech', 'underground-city'];

function loadSavedState(): AuraRupeeState {
  if (typeof window === 'undefined') return createInitialState();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return createInitialState();
    const parsed = JSON.parse(raw) as Partial<AuraRupeeState>;
    const base = createInitialState();
    return {
      ...base,
      ...parsed,
      budgets: { ...base.budgets, ...(parsed.budgets ?? {}) },
      savingsGoal: { ...base.savingsGoal, ...(parsed.savingsGoal ?? {}) },
      avatar: { ...base.avatar, ...(parsed.avatar ?? {}) },
      companion: { ...base.companion, ...(parsed.companion ?? {}) },
      audio: { ...base.audio, ...(parsed.audio ?? {}) },
    };
  } catch {
    return createInitialState();
  }
}

export default function App() {
  const [state, setState] = useState<AuraRupeeState>(loadSavedState);
  const [backendDna, setBackendDna] = useState<FinancialDnaReport | null>(null);
  const [backendConnected, setBackendConnected] = useState(false);
  const [screenMode, setScreenMode] = useState<'title' | 'playing'>(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      if (params.get('autostart') === '1') return 'playing';
    }
    return 'title';
  });
  const [destination, setDestination] = useState<DestinationId>('plaza');
  const [selectedBossId, setSelectedBossId] = useState<BossId>('hunger-monster');
  const [audioUnlocked, setAudioUnlocked] = useState(false);
  const [cinematicPulse, setCinematicPulse] = useState<CinematicPulse | null>(null);
  const pulseTimerRef = useRef<number | null>(null);
  const hydratedRef = useRef(false);
  const suppressAutoSaveRef = useRef(false);
  const dirtySaveRef = useRef(false);
  const saveTimerRef = useRef<number | null>(null);
  const latestStateRef = useRef(state);
  latestStateRef.current = state;

  const triggerPulse = useCallback(
    (kind: CinematicPulse['kind'], label: string, sublabel?: string) => {
      if (state.reducedMotion) return;
      if (pulseTimerRef.current !== null) {
        window.clearTimeout(pulseTimerRef.current);
      }
      setCinematicPulse({ key: Date.now(), kind, label, sublabel });
      pulseTimerRef.current = window.setTimeout(
        () => setCinematicPulse(null),
        kind === 'arrival' ? 920 : 540
      );
    },
    [state.reducedMotion]
  );

  // Persist to localStorage & debounced backend SQLite sync
  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // ignore storage quota errors
    }
    if (!hydratedRef.current || !backendConnected) return;
    if (suppressAutoSaveRef.current) {
      suppressAutoSaveRef.current = false;
      dirtySaveRef.current = false;
      return;
    }
    dirtySaveRef.current = true;
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
    }
    saveTimerRef.current = window.setTimeout(() => {
      saveTimerRef.current = null;
      dirtySaveRef.current = false;
      saveWorldState(latestStateRef.current)
        .then((bundle) => {
          setBackendDna(bundle.dna);
        })
        .catch(() => {
          // keep local state if backend temporarily unreachable
        });
    }, 350);
  }, [state, backendConnected]);

  // Initial hydration from FastAPI + SQLite + AI backend
  useEffect(() => {
    let active = true;
    fetchWorldBundle()
      .then((bundle) => {
        if (!active) return;
        suppressAutoSaveRef.current = true;
        hydratedRef.current = true;
        setBackendConnected(true);
        setState(bundle.state);
        setBackendDna(bundle.dna);
      })
      .catch(() => {
        if (!active) return;
        hydratedRef.current = true;
        setBackendConnected(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const flushPendingSave = useCallback(async () => {
    if (!backendConnected) return;
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    if (dirtySaveRef.current) {
      dirtySaveRef.current = false;
      try {
        const bundle = await saveWorldState(latestStateRef.current);
        setBackendDna(bundle.dna);
      } catch {
        // ignore
      }
    }
  }, [backendConnected]);

  // Sync body dataset attributes & reduced-motion class
  useEffect(() => {
    document.body.dataset.state = screenMode;
    document.body.dataset.theme = state.theme;
    document.documentElement.dataset.theme = state.theme;
    document.body.classList.toggle('reduced-motion', state.reducedMotion);
  }, [screenMode, state.theme, state.reducedMotion]);

  // Sync audio theme, battle intensity & volume settings once unlocked
  useEffect(() => {
    if (!audioUnlocked) return;
    soundEngine.setTheme(state.theme);
    soundEngine.setBattleMode(destination === 'battle');
    soundEngine.updateSettings(state.audio);
  }, [audioUnlocked, state.theme, state.audio, destination]);

  const ensureAudioUnlocked = useCallback(() => {
    if (!audioUnlocked) {
      setAudioUnlocked(true);
    }
    soundEngine.unlockAndStart(state.theme, state.audio);
  }, [audioUnlocked, state.theme, state.audio]);

  const handleStartGame = useCallback(() => {
    ensureAudioUnlocked();
    soundEngine.playSfx('portal');
    document.body.dataset.state = 'playing';
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
    setScreenMode('playing');
    setDestination('plaza');
    triggerPulse('arrival', 'Aura Nexus', 'Restoring Financial Equilibrium');
  }, [ensureAudioUnlocked, triggerPulse]);

  const tierInfo = useMemo(() => getExplorerTier(state.flexTokens), [state.flexTokens]);

  const localDnaReport = useMemo(
    () =>
      computeFinancialDna({
        monthlyIncome: state.monthlyIncome,
        transactions: state.transactions,
        budgets: state.budgets,
        watchlist: state.watchlist,
        bosses: state.bosses,
      }),
    [state.monthlyIncome, state.transactions, state.budgets, state.watchlist, state.bosses]
  );

  const dnaReport = backendDna ?? localDnaReport;

  const activeBossesCount = state.bosses.filter((b) => b.status === 'active').length;
  const pacifiedBossCount = state.bosses.length - activeBossesCount;

  const handleChangeTheme = (theme: ThemeId) => {
    setState((prev) => ({ ...prev, theme }));
    if (screenMode === 'playing') {
      soundEngine.playSfx('theme-shift');
      triggerPulse(
        'theme',
        theme === 'neon-cyberpunk'
          ? 'Neon Cyberpunk'
          : theme === 'fantasy-tech'
            ? 'Fantasy Tech'
            : 'Underground City',
        'World Resonance Shifted'
      );
    }
  };

  const handleCycleTheme = () => {
    ensureAudioUnlocked();
    const idx = THEME_ORDER.indexOf(state.theme);
    const next = THEME_ORDER[(idx + 1) % THEME_ORDER.length];
    handleChangeTheme(next);
  };

  const handleToggleMute = () => {
    ensureAudioUnlocked();
    setState((prev) => ({
      ...prev,
      audio: { ...prev.audio, muted: !prev.audio.muted },
    }));
  };

  const handleNavigate = (dest: DestinationId) => {
    ensureAudioUnlocked();
    if (dest !== destination) {
      if (dest === 'plaza' && destination !== 'plaza') {
        useWorldStore.getState().setLastRoomExited(destination);
      }
      soundEngine.playSfx(dest === 'battle' ? 'encounter' : 'portal');
      triggerPulse('portal', DESTINATION_TITLES[dest]);
    }
    setDestination(dest);
  };

  const handleSelectBossInArena = (bossId: BossId) => {
    ensureAudioUnlocked();
    setSelectedBossId(bossId);
    if (destination !== 'battle') {
      soundEngine.playSfx('encounter');
      triggerPulse('portal', DESTINATION_TITLES.battle);
    }
    setDestination('battle');
  };

  // Transactions & Budgets handlers
  const handleAddTransaction = (tx: Omit<Transaction, 'id'>) => {
    setState((prev) => ({
      ...prev,
      transactions: [{ ...tx, id: `tx-${Date.now()}` }, ...prev.transactions],
    }));
  };

  const handleUpdateTransaction = (updated: Transaction) => {
    setState((prev) => ({
      ...prev,
      transactions: prev.transactions.map((t) => (t.id === updated.id ? updated : t)),
    }));
  };

  const handleDeleteTransaction = (id: string) => {
    setState((prev) => ({
      ...prev,
      transactions: prev.transactions.filter((t) => t.id !== id),
    }));
  };

  const handleUpdateBudgets = (budgets: CategoryBudgets) => {
    setState((prev) => ({ ...prev, budgets }));
  };

  // Boss & Side Quest handlers
  const handleAcceptBossMission = (bossId: BossId, missionId: string) => {
    setState((prev) => ({
      ...prev,
      bosses: prev.bosses.map((b) =>
        b.id !== bossId
          ? b
          : {
              ...b,
              missions: b.missions.map((m) =>
                m.id === missionId ? { ...m, status: 'accepted' } : m
              ),
            }
      ),
    }));
  };

  const handleAbandonBossMission = (bossId: BossId, missionId: string) => {
    setState((prev) => ({
      ...prev,
      bosses: prev.bosses.map((b) =>
        b.id !== bossId
          ? b
          : {
              ...b,
              missions: b.missions.map((m) =>
                m.id === missionId ? { ...m, status: 'available' } : m
              ),
            }
      ),
    }));
  };

  const handleClaimBossMission = (bossId: BossId, missionId: string) => {
    const syncClaim = async () => {
      if (!backendConnected) return;
      await flushPendingSave();
      try {
        const bundle = await claimBossMissionApi(bossId, missionId);
        suppressAutoSaveRef.current = true;
        setState(bundle.state);
        setBackendDna(bundle.dna);
      } catch {
        // fallback to optimistic state
      }
    };

    if (backendConnected) {
      // Flush pending pre-claim state before updating optimistic UI
      void syncClaim();
    }

    if (backendConnected) {
      suppressAutoSaveRef.current = true;
    }

    setState((prev) => {
      const targetBoss = prev.bosses.find((b) => b.id === bossId);
      const targetMission = targetBoss?.missions.find((m) => m.id === missionId);
      if (!targetBoss || !targetMission || targetMission.status === 'claimed') return prev;

      const { updatedBoss, justPacified } = applyBossMissionDamage(targetBoss, missionId);
      const earned = calculateQuestTokenReward(targetMission.baseTokens, prev.flexiFiMode);
      const bonusPacify = justPacified
        ? calculateQuestTokenReward(100, prev.flexiFiMode)
        : 0;
      const totalGain = earned + bonusPacify;

      const ledgerEntries = [
        {
          id: `rl-${Date.now()}`,
          title: `${targetBoss.name}: ${targetMission.title}`,
          deltaTokens: earned,
          kind: 'boss' as const,
          date: '2026-12-04',
          multiplierUsed: calculateQuestTokenReward(100, prev.flexiFiMode) / 100,
        },
        ...(justPacified
          ? [
              {
                id: `rl-${Date.now() + 1}`,
                title: `${targetBoss.name} Pacified Bonus`,
                deltaTokens: bonusPacify,
                kind: 'bonus' as const,
                date: '2026-12-04',
              },
            ]
          : []),
      ];

      if (justPacified) {
        soundEngine.playSfx('pacified');
      }

      return {
        ...prev,
        flexTokens: prev.flexTokens + totalGain,
        bosses: prev.bosses.map((b) => (b.id === bossId ? updatedBoss : b)),
        rewardLedger: [...ledgerEntries, ...prev.rewardLedger],
      };
    });
  };

  const handleAcceptSideQuest = (questId: string) => {
    setState((prev) => ({
      ...prev,
      sideQuests: prev.sideQuests.map((q) =>
        q.id === questId ? { ...q, status: 'accepted' } : q
      ),
    }));
  };

  const handleAbandonSideQuest = (questId: string) => {
    setState((prev) => ({
      ...prev,
      sideQuests: prev.sideQuests.map((q) =>
        q.id === questId ? { ...q, status: 'available' } : q
      ),
    }));
  };

  const handleClaimSideQuest = (questId: string) => {
    if (backendConnected) {
      suppressAutoSaveRef.current = true;
      void (async () => {
        await flushPendingSave();
        try {
          const bundle = await claimSideQuestApi(questId);
          suppressAutoSaveRef.current = true;
          setState(bundle.state);
          setBackendDna(bundle.dna);
        } catch {
          // keep optimistic state
        }
      })();
    }

    setState((prev) => {
      const quest = prev.sideQuests.find((q) => q.id === questId);
      if (!quest || quest.status === 'claimed') return prev;
      const earned = calculateQuestTokenReward(quest.baseTokens, prev.flexiFiMode);
      return {
        ...prev,
        flexTokens: prev.flexTokens + earned,
        sideQuests: prev.sideQuests.map((q) =>
          q.id === questId ? { ...q, status: 'claimed' } : q
        ),
        rewardLedger: [
          {
            id: `rl-${Date.now()}`,
            title: quest.title,
            deltaTokens: earned,
            kind: 'quest',
            date: '2026-12-04',
            multiplierUsed: calculateQuestTokenReward(100, prev.flexiFiMode) / 100,
          },
          ...prev.rewardLedger,
        ],
      };
    });
  };

  // Decision Lab handlers
  const handleAddToWatchlist = (item: Omit<WatchlistItem, 'id'>) => {
    setState((prev) => ({
      ...prev,
      watchlist: [{ ...item, id: `wl-${Date.now()}` }, ...prev.watchlist],
    }));
  };

  const handleUpdateWatchlistStatus = (id: string, status: WatchlistItem['status']) => {
    setState((prev) => ({
      ...prev,
      watchlist: prev.watchlist.map((w) => (w.id === id ? { ...w, status } : w)),
    }));
  };

  const handleBoostSavingsGoal = (amount: number) => {
    setState((prev) => ({
      ...prev,
      savingsGoal: {
        ...prev.savingsGoal,
        currentSaved: prev.savingsGoal.currentSaved + amount,
      },
    }));
  };

  const handleUpdateSavingsGoal = (savingsGoal: SavingsGoal) => {
    setState((prev) => ({ ...prev, savingsGoal }));
  };

  // Vault handlers
  const handleUnlockVaultItem = (itemId: string) => {
    if (backendConnected) {
      suppressAutoSaveRef.current = true;
      void (async () => {
        await flushPendingSave();
        try {
          const bundle = await unlockVaultItemApi(itemId);
          suppressAutoSaveRef.current = true;
          setState(bundle.state);
          setBackendDna(bundle.dna);
        } catch {
          // keep optimistic state
        }
      })();
    }

    setState((prev) => {
      const item = prev.vaultItems.find((v) => v.id === itemId);
      if (!item || item.unlocked || prev.flexTokens < item.cost) return prev;
      return {
        ...prev,
        flexTokens: prev.flexTokens - item.cost,
        vaultItems: prev.vaultItems.map((v) =>
          v.id === itemId ? { ...v, unlocked: true } : v
        ),
        rewardLedger: [
          {
            id: `rl-${Date.now()}`,
            title: `Unlocked ${item.name}`,
            deltaTokens: -item.cost,
            kind: 'purchase',
            date: '2026-12-04',
          },
          ...prev.rewardLedger,
        ],
      };
    });
  };

  const handleEquipVaultItem = (item: VaultUnlockItem) => {
    setState((prev) => {
      if (!item.unlocked) return prev;
      if (item.category === 'Avatar Accessory') {
        return {
          ...prev,
          avatar: { ...prev.avatar, accessory: item.valueKey as AvatarConfig['accessory'] },
        };
      }
      if (item.category === 'Avatar Aura') {
        return {
          ...prev,
          avatar: { ...prev.avatar, auraEffect: item.valueKey as AvatarConfig['auraEffect'] },
        };
      }
      if (item.category === 'Companion Accessory') {
        return {
          ...prev,
          companion: {
            ...prev.companion,
            accessory: item.valueKey as CompanionConfig['accessory'],
          },
        };
      }
      return {
        ...prev,
        companion: {
          ...prev.companion,
          auraEffect: item.valueKey as CompanionConfig['auraEffect'],
        },
      };
    });
  };

  // Avatar & Settings handlers
  const handleUpdateAvatar = (avatar: AvatarConfig) => {
    setState((prev) => ({ ...prev, avatar }));
  };

  const handleUpdateCompanion = (companion: CompanionConfig) => {
    setState((prev) => ({ ...prev, companion }));
  };

  const handleChangeFlexiFiMode = (flexiFiMode: FlexiFiMode) => {
    setState((prev) => ({ ...prev, flexiFiMode }));
  };

  const handleToggleReducedMotion = () => {
    setState((prev) => ({ ...prev, reducedMotion: !prev.reducedMotion }));
  };

  const handleUpdateAudio = (audio: AudioSettings) => {
    ensureAudioUnlocked();
    setState((prev) => ({ ...prev, audio }));
  };

  const handleResetDemo = () => {
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    dirtySaveRef.current = false;
    if (backendConnected) {
      suppressAutoSaveRef.current = true;
      resetWorldState()
        .then((bundle) => {
          suppressAutoSaveRef.current = true;
          setState(bundle.state);
          setBackendDna(bundle.dna);
        })
        .catch(() => {
          // keep local reset
        });
    }
    const fresh = createInitialState();
    setState(fresh);
    setSelectedBossId('hunger-monster');
    setDestination('plaza');
  };

  if (screenMode === 'title') {
    return (
      <TitleScreen
        theme={state.theme}
        onChangeTheme={handleChangeTheme}
        avatar={state.avatar}
        companion={state.companion}
        reducedMotion={state.reducedMotion}
        onStart={handleStartGame}
      />
    );
  }

  return (
    <div className="relative min-h-screen w-full" onPointerDown={ensureAudioUnlocked}>
      <CinematicTransitionOverlay
        pulse={cinematicPulse}
        theme={state.theme}
        reducedMotion={state.reducedMotion}
      />

      <HudOverlay
        currentDestination={destination}
        avatar={state.avatar}
        flexTokens={state.flexTokens}
        tier={tierInfo.tier}
        flexiFiMode={state.flexiFiMode}
        theme={state.theme}
        muted={state.audio.muted}
        pacifiedBossCount={pacifiedBossCount}
        onNavigate={handleNavigate}
        onCycleTheme={handleCycleTheme}
        onToggleMute={handleToggleMute}
      />

      <motion.div
        key={destination}
        initial={state.reducedMotion ? false : { opacity: 0, scale: destination === 'plaza' ? 0.92 : 0.97 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: state.reducedMotion ? 0 : 0.34, ease: [0.16, 1, 0.3, 1] }}
      >
        {destination === 'plaza' && (
          <Suspense
            fallback={
              <AuraNexusPlaza
                theme={state.theme}
                reducedMotion={state.reducedMotion}
                avatar={state.avatar}
                companion={state.companion}
                activeBossesCount={activeBossesCount}
                onEnterDestination={handleNavigate}
              />
            }
          >
            <AuraNexus3DWorld
              theme={state.theme}
              reducedMotion={state.reducedMotion}
              avatar={state.avatar}
              companion={state.companion}
              activeBossesCount={activeBossesCount}
              onEnterDestination={handleNavigate}
            />
          </Suspense>
        )}

      {destination === 'dashboard' && (
        <DashboardRoom
          state={state}
          dna={dnaReport}
          onExitToPlaza={() => handleNavigate('plaza')}
          onNavigate={handleNavigate}
          onSelectBossInArena={handleSelectBossInArena}
        />
      )}

      {destination === 'battle' && (
        <BattleArenaRoom
          state={state}
          selectedBossId={selectedBossId}
          onSelectBoss={setSelectedBossId}
          onExitToPlaza={() => handleNavigate('plaza')}
          onNavigate={handleNavigate}
          onAcceptBossMission={handleAcceptBossMission}
          onAbandonBossMission={handleAbandonBossMission}
          onClaimBossMission={handleClaimBossMission}
          onAcceptSideQuest={handleAcceptSideQuest}
          onAbandonSideQuest={handleAbandonSideQuest}
          onClaimSideQuest={handleClaimSideQuest}
        />
      )}

      {destination === 'economy' && (
        <EconomyTerminalRoom
          state={state}
          onExitToPlaza={() => handleNavigate('plaza')}
          onAddTransaction={handleAddTransaction}
          onUpdateTransaction={handleUpdateTransaction}
          onDeleteTransaction={handleDeleteTransaction}
          onUpdateBudgets={handleUpdateBudgets}
        />
      )}

      {destination === 'archive' && (
        <MindArchiveRoom
          state={state}
          dna={dnaReport}
          onExitToPlaza={() => handleNavigate('plaza')}
          onNavigate={handleNavigate}
          onSelectBossInArena={handleSelectBossInArena}
        />
      )}

      {destination === 'simulator' && (
        <FutureSimulatorRoom
          state={state}
          onExitToPlaza={() => handleNavigate('plaza')}
          onAddToWatchlist={handleAddToWatchlist}
          onUpdateWatchlistStatus={handleUpdateWatchlistStatus}
          onLogPurchaseNow={handleAddTransaction}
          onBoostSavingsGoal={handleBoostSavingsGoal}
          onUpdateSavingsGoal={handleUpdateSavingsGoal}
        />
      )}

      {destination === 'vault' && (
        <AchievementVaultRoom
          state={state}
          onExitToPlaza={() => handleNavigate('plaza')}
          onUnlockVaultItem={handleUnlockVaultItem}
          onEquipVaultItem={handleEquipVaultItem}
        />
      )}

      {destination === 'avatar' && (
        <AvatarStudioRoom
          state={state}
          onExitToPlaza={() => handleNavigate('plaza')}
          onUpdateAvatar={handleUpdateAvatar}
          onUpdateCompanion={handleUpdateCompanion}
        />
      )}

      {destination === 'settings' && (
        <SettingsRoom
          state={state}
          onExitToPlaza={() => handleNavigate('plaza')}
          onChangeTheme={handleChangeTheme}
          onChangeFlexiFiMode={handleChangeFlexiFiMode}
          onToggleReducedMotion={handleToggleReducedMotion}
          onUpdateAudio={handleUpdateAudio}
          onResetDemo={handleResetDemo}
        />
      )}
      </motion.div>
    </div>
  );
}
