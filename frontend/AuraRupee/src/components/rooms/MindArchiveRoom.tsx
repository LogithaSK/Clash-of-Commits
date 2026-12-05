import { useState } from 'react';
import { ArrowRight, BrainCircuit, Sparkles } from 'lucide-react';
import type {
  AuraRupeeState,
  BossId,
  DestinationId,
  FinancialDnaReport,
} from '../../types/aurarupee';
import { fetchAiCoachAdvice, type AiCoachResponse } from '../../api/client';
import { ModularRoomFrame } from '../world/ModularRoomFrame';

interface MindArchiveRoomProps {
  state: AuraRupeeState;
  dna: FinancialDnaReport;
  onExitToPlaza: () => void;
  onNavigate: (dest: DestinationId) => void;
  onSelectBossInArena: (bossId: BossId) => void;
}

export function MindArchiveRoom({
  state,
  dna,
  onExitToPlaza,
  onNavigate,
  onSelectBossInArena,
}: MindArchiveRoomProps) {
  const [coachQuestion, setCoachQuestion] = useState('');
  const [coachReply, setCoachReply] = useState<AiCoachResponse | null>(null);
  const [coachLoading, setCoachLoading] = useState(false);

  const handleAskCoach = async () => {
    setCoachLoading(true);
    try {
      const res = await fetchAiCoachAdvice(coachQuestion.trim() || undefined, {
        monthlyIncome: state.monthlyIncome,
        transactions: state.transactions,
        budgets: state.budgets,
        watchlist: state.watchlist,
        bosses: state.bosses,
        flexiFiMode: state.flexiFiMode,
      });
      setCoachReply(res);
    } catch {
      setCoachReply({
        advice:
          dna.insights[0] ??
          'Protect essential needs first and focus on your next active boss mission.',
        source: 'local-fallback',
        archetype: dna.archetype,
        modeSummary: dna.modeSummary ?? '',
        microLessons: dna.microLessons ?? [],
        suggestedMissionIds: dna.suggestedMissionIds,
      });
    } finally {
      setCoachLoading(false);
    }
  };

  const suggestedMissions = dna.suggestedMissionIds
    .map((mId) => {
      for (const b of state.bosses) {
        const found = b.missions.find((m) => m.id === mId);
        if (found) return { boss: b, mission: found };
      }
      return null;
    })
    .filter((item): item is NonNullable<typeof item> => item !== null);

  return (
    <ModularRoomFrame
      destination="archive"
      title="Mind Archive — Financial DNA"
      subtitle="Rule-based spending analysis, transparent trait scores, and tailored next missions"
      theme={state.theme}
      reducedMotion={state.reducedMotion}
      onExitToPlaza={onExitToPlaza}
    >
      {/* Archetype Hero Summary */}
      <div className="p-5 sm:p-6 rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="space-y-2 max-w-2xl">
          <div className="inline-flex items-center gap-2 text-xs font-medium text-[var(--accent-primary)]">
            <BrainCircuit className="w-4 h-4" />
            <span>Deterministic Rule-Based Profile</span>
          </div>
          <h2 className="font-display text-2xl sm:text-3xl font-bold text-[var(--text-primary)]">
            {dna.archetype}
          </h2>
          <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
            {dna.archetypeSummary}
          </p>
        </div>

        <div className="flex items-center gap-6 shrink-0">
          <div>
            <div className="text-xs text-[var(--text-muted)]">Essential Spend</div>
            <div className="font-mono-num text-xl font-bold text-emerald-400">
              ₹{dna.essentialSpend.toLocaleString('en-IN')}
            </div>
            <div className="text-[11px] text-[var(--text-muted)]">
              {dna.essentialSharePercent}% of total
            </div>
          </div>
          <div className="h-10 w-px bg-[var(--border-subtle)]" />
          <div>
            <div className="text-xs text-[var(--text-muted)]">Flex / Discretionary</div>
            <div className="font-mono-num text-xl font-bold text-[var(--accent-secondary)]">
              ₹{dna.discretionarySpend.toLocaleString('en-IN')}
            </div>
            <div className="text-[11px] text-[var(--text-muted)]">
              {100 - dna.essentialSharePercent}% of total
            </div>
          </div>
        </div>
      </div>

      {/* 4 Boss-Aligned Trait Axes with Transparent Calculations */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {dna.traits.map((trait) => (
          <div
            key={trait.key}
            className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3"
          >
            <div className="flex items-baseline justify-between gap-3">
              <div>
                <h3 className="font-display text-base font-semibold text-[var(--text-primary)]">
                  {trait.label}
                </h3>
                <div className="text-xs text-[var(--text-muted)]">Linked Shadow: {trait.bossName}</div>
              </div>
              <span className="font-mono-num text-xl font-bold text-[var(--accent-primary)]">
                {trait.score}%
              </span>
            </div>

            <div className="h-2.5 rounded-full bg-black/45 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{
                  width: `${trait.score}%`,
                  backgroundColor:
                    trait.score >= 70
                      ? '#34d399'
                      : trait.score >= 50
                        ? 'var(--accent-primary)'
                        : '#fb923c',
                }}
              />
            </div>

            <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
              {trait.explanation}
            </p>
          </div>
        ))}
      </div>

      {/* Insights + Suggested Missions */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-6 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
          <h3 className="font-display text-lg font-semibold text-[var(--text-primary)]">
            Rule-Based Observations
          </h3>
          <ul className="space-y-2.5 text-sm text-[var(--text-secondary)]">
            {dna.insights.map((line, i) => (
              <li key={i} className="p-3 rounded-lg bg-[var(--bg-surface-elevated)]">
                {line}
              </li>
            ))}
          </ul>
        </section>

        <section className="lg:col-span-6 p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-lg font-semibold text-[var(--text-primary)]">
              Suggested Missions
            </h3>
            <button
              type="button"
              onClick={() => onNavigate('battle')}
              className="text-xs font-medium text-[var(--accent-primary)] hover:underline cursor-pointer"
            >
              All Missions
            </button>
          </div>

          {suggestedMissions.length === 0 ? (
            <p className="text-sm text-[var(--text-secondary)]">
              All primary boss missions are currently cleared! Try Weekly Challenges in Battle District.
            </p>
          ) : (
            <div className="space-y-3">
              {suggestedMissions.map(({ boss, mission }) => (
                <div
                  key={mission.id}
                  className="p-3.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-elevated)] flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <div className="text-xs text-[var(--text-muted)]">
                      {boss.name} · Mission {mission.order}
                    </div>
                    <div className="font-display text-sm font-semibold text-[var(--text-primary)]">
                      {mission.title}
                    </div>
                    <div className="text-xs text-[var(--text-secondary)] truncate">
                      {mission.criteriaText}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onSelectBossInArena(boss.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-slate-950 shrink-0 cursor-pointer"
                  >
                    <span>Challenge</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Live AI Coach & Micro-Lessons */}
      <section className="p-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--accent-primary)]">
            <Sparkles className="w-4 h-4" />
            <span>Ask Lumi — AI Financial Coach</span>
          </div>
          {dna.modeSummary && (
            <span className="text-xs text-[var(--text-muted)]">{dna.modeSummary}</span>
          )}
        </div>

        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={coachQuestion}
            onChange={(e) => setCoachQuestion(e.target.value)}
            placeholder="Ask about your spending habits, Food Boss, or savings pace..."
            className="flex-1 px-3.5 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-sm text-[var(--text-primary)] focus:outline-none focus:border-[var(--accent-primary)]"
          />
          <button
            type="button"
            disabled={coachLoading}
            onClick={handleAskCoach}
            className="px-4 py-2 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-slate-950 hover:brightness-110 disabled:opacity-60 cursor-pointer whitespace-nowrap"
          >
            {coachLoading ? 'Analyzing...' : 'Get AI Guidance'}
          </button>
        </div>

        {coachReply && (
          <div className="p-4 rounded-xl border border-[var(--border-strong)] bg-[var(--bg-surface-elevated)] space-y-2">
            <div className="text-xs font-medium text-[var(--accent-primary)]">
              Lumi Guidance ({coachReply.source})
            </div>
            <p className="text-sm text-[var(--text-primary)] leading-relaxed">
              {coachReply.advice}
            </p>
            {coachReply.microLessons.length > 0 && (
              <ul className="pt-1 space-y-1 text-xs text-[var(--text-secondary)]">
                {coachReply.microLessons.map((lesson, idx) => (
                  <li key={idx}>• {lesson}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>
    </ModularRoomFrame>
  );
}
