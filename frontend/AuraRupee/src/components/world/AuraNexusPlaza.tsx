import { useEffect, useRef, useState } from 'react';
import { Compass } from 'lucide-react';
import type {
  AvatarConfig,
  AvatarPose,
  CompanionConfig,
  DestinationId,
  ThemeId,
} from '../../types/aurarupee';
import { PlayerAvatarSvg } from '../characters/PlayerAvatarSvg';
import { CompanionSvg } from '../characters/CompanionSvg';
import { ThemeBackdrop } from './ThemeBackdrop';
import { soundEngine } from '../../audio/soundEngine';

export interface PlazaLandmark {
  id: Exclude<DestinationId, 'plaza' | 'settings'>;
  name: string;
  shortDesc: string;
  x: number;
  y: number;
  glyph: 'plaza' | 'battle' | 'economy' | 'archive' | 'simulator' | 'vault' | 'avatar';
}

export const PLAZA_LANDMARKS: PlazaLandmark[] = [
  {
    id: 'dashboard',
    name: 'Nexus Plaza',
    shortDesc: 'Financial overview & daily balance',
    x: 800,
    y: 250,
    glyph: 'plaza',
  },
  {
    id: 'battle',
    name: 'Battle District',
    shortDesc: '4 bosses & sequential missions',
    x: 1190,
    y: 340,
    glyph: 'battle',
  },
  {
    id: 'economy',
    name: 'Economy Terminal',
    shortDesc: 'Transactions, categories & budgets',
    x: 1210,
    y: 660,
    glyph: 'economy',
  },
  {
    id: 'archive',
    name: 'Mind Archive',
    shortDesc: 'Financial DNA & spending patterns',
    x: 800,
    y: 725,
    glyph: 'archive',
  },
  {
    id: 'simulator',
    name: 'Future Simulator',
    shortDesc: 'Decision Lab & 7-day watchlist',
    x: 390,
    y: 660,
    glyph: 'simulator',
  },
  {
    id: 'vault',
    name: 'Achievement Vault',
    shortDesc: 'Flex Tokens, tiers & unlocks',
    x: 410,
    y: 340,
    glyph: 'vault',
  },
  {
    id: 'avatar',
    name: 'Avatar Studio',
    shortDesc: 'Customise Explorer & Crystal Wisp',
    x: 560,
    y: 210,
    glyph: 'avatar',
  },
];

const WORLD_WIDTH = 1600;
const WORLD_HEIGHT = 1000;
const SPAWN_X = 800;
const SPAWN_Y = 500;
const INTERACT_RADIUS = 135;

interface AuraNexusPlazaProps {
  theme: ThemeId;
  reducedMotion: boolean;
  avatar: AvatarConfig;
  companion: CompanionConfig;
  activeBossesCount: number;
  onEnterDestination: (dest: DestinationId) => void;
}

export function AuraNexusPlaza({
  theme,
  reducedMotion,
  avatar,
  companion,
  activeBossesCount,
  onEnterDestination,
}: AuraNexusPlazaProps) {
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const worldLayerRef = useRef<HTMLDivElement | null>(null);
  const playerWrapperRef = useRef<HTMLDivElement | null>(null);
  const companionWrapperRef = useRef<HTMLDivElement | null>(null);

  const posRef = useRef({ x: SPAWN_X, y: SPAWN_Y });
  const targetRef = useRef<{ x: number; y: number } | null>(null);
  const keysRef = useRef<Set<string>>(new Set());
  const joyVecRef = useRef({ dx: 0, dy: 0 });
  const stepSoundTimerRef = useRef(0);

  const [nearbyLandmark, setNearbyLandmark] = useState<PlazaLandmark | null>(null);
  const [avatarPose, setAvatarPose] = useState<AvatarPose>('idle');
  const [facing, setFacing] = useState<'left' | 'right'>('right');
  const [joyOffset, setJoyOffset] = useState({ x: 0, y: 0 });
  const joyBaseRef = useRef<{ cx: number; cy: number } | null>(null);

  // Store callback in ref to avoid tearing down animation loop
  const enterRef = useRef(onEnterDestination);
  enterRef.current = onEnterDestination;

  const nearbyRef = useRef<PlazaLandmark | null>(null);
  nearbyRef.current = nearbyLandmark;

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = document.activeElement?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      const key = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(key)) {
        keysRef.current.add(key);
        targetRef.current = null; // manual keys cancel click-to-walk target
      }
      if (key === 'e' && nearbyRef.current) {
        e.preventDefault();
        soundEngine.playSfx('enter');
        enterRef.current(nearbyRef.current.id);
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      keysRef.current.delete(e.key.toLowerCase());
    };

    const clearInputs = () => {
      keysRef.current.clear();
      joyVecRef.current = { dx: 0, dy: 0 };
      setJoyOffset({ x: 0, y: 0 });
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    window.addEventListener('blur', clearInputs);
    document.addEventListener('visibilitychange', clearInputs);

    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('blur', clearInputs);
      document.removeEventListener('visibilitychange', clearInputs);
    };
  }, []);

  useEffect(() => {
    let rafId = 0;
    let lastTime = performance.now();
    let prevPose: AvatarPose = 'idle';
    let prevFacing: 'left' | 'right' = 'right';
    let prevNearId: string | null = null;
    let compX = SPAWN_X - 58;
    let compY = SPAWN_Y - 34;

    const updateTransforms = () => {
      const vw = viewportRef.current?.clientWidth || window.innerWidth;
      const vh = viewportRef.current?.clientHeight || window.innerHeight;
      const camX = Math.max(
        Math.min(0, vw / 2 - posRef.current.x),
        Math.min(0, vw - WORLD_WIDTH)
      );
      const camY = Math.max(
        Math.min(0, vh / 2 - posRef.current.y),
        Math.min(0, vh - WORLD_HEIGHT)
      );

      if (worldLayerRef.current) {
        worldLayerRef.current.style.transform = `translate3d(${camX.toFixed(1)}px, ${camY.toFixed(1)}px, 0)`;
      }
      if (playerWrapperRef.current) {
        playerWrapperRef.current.style.transform = `translate3d(${(posRef.current.x - 42).toFixed(1)}px, ${(posRef.current.y - 68).toFixed(1)}px, 0)`;
      }
      if (companionWrapperRef.current) {
        companionWrapperRef.current.style.transform = `translate3d(${(compX - 28).toFixed(1)}px, ${(compY - 36).toFixed(1)}px, 0)`;
      }
    };

    updateTransforms();

    const tick = (now: number) => {
      const dt = Math.min((now - lastTime) / 1000, 0.05);
      lastTime = now;

      let vx = 0;
      let vy = 0;
      const keys = keysRef.current;

      if (keys.has('w') || keys.has('arrowup')) vy -= 1;
      if (keys.has('s') || keys.has('arrowdown')) vy += 1;
      if (keys.has('a') || keys.has('arrowleft')) vx -= 1;
      if (keys.has('d') || keys.has('arrowright')) vx += 1;

      if (Math.abs(joyVecRef.current.dx) > 0.08 || Math.abs(joyVecRef.current.dy) > 0.08) {
        vx += joyVecRef.current.dx;
        vy += joyVecRef.current.dy;
      }

      if (vx === 0 && vy === 0 && targetRef.current) {
        const dx = targetRef.current.x - posRef.current.x;
        const dy = targetRef.current.y - posRef.current.y;
        const dist = Math.hypot(dx, dy);
        if (dist > 10) {
          vx = dx / dist;
          vy = dy / dist;
        } else {
          targetRef.current = null;
        }
      }

      const mag = Math.hypot(vx, vy);
      const speed = keys.has('shift') ? 340 : 250;
      let nextPose: AvatarPose = 'idle';

      if (mag > 0.05) {
        const nx = vx / mag;
        const ny = vy / mag;
        posRef.current.x = Math.max(90, Math.min(WORLD_WIDTH - 90, posRef.current.x + nx * speed * dt));
        posRef.current.y = Math.max(90, Math.min(WORLD_HEIGHT - 90, posRef.current.y + ny * speed * dt));

        nextPose = speed > 280 ? 'running' : 'walking';
        if (Math.abs(nx) > 0.15) {
          const nextFace: 'left' | 'right' = nx < 0 ? 'left' : 'right';
          if (nextFace !== prevFacing) {
            prevFacing = nextFace;
            setFacing(nextFace);
          }
        }

        stepSoundTimerRef.current += dt;
        if (stepSoundTimerRef.current > 0.34) {
          stepSoundTimerRef.current = 0;
          soundEngine.playSfx('step');
        }
      }

      if (nextPose !== prevPose) {
        prevPose = nextPose;
        setAvatarPose(nextPose);
      }

      // Smooth companion follow lag
      const desiredCompX = posRef.current.x + (prevFacing === 'right' ? -56 : 56);
      const desiredCompY = posRef.current.y - 28;
      compX += (desiredCompX - compX) * Math.min(1, dt * 6);
      compY += (desiredCompY - compY) * Math.min(1, dt * 6);

      // Proximity landmark check
      let closest: PlazaLandmark | null = null;
      let closestDist = INTERACT_RADIUS;
      for (const lm of PLAZA_LANDMARKS) {
        const d = Math.hypot(lm.x - posRef.current.x, lm.y - posRef.current.y);
        if (d < closestDist) {
          closestDist = d;
          closest = lm;
        }
      }
      const nextNearId = closest ? closest.id : null;
      if (nextNearId !== prevNearId) {
        prevNearId = nextNearId;
        setNearbyLandmark(closest);
      }

      updateTransforms();
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    window.addEventListener('resize', updateTransforms);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('resize', updateTransforms);
    };
  }, []);

  const handleFloorClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest('button')) return;
    if (!worldLayerRef.current) return;
    const rect = worldLayerRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;
    targetRef.current = {
      x: Math.max(90, Math.min(WORLD_WIDTH - 90, clickX)),
      y: Math.max(90, Math.min(WORLD_HEIGHT - 90, clickY)),
    };
  };

  return (
    <div
      ref={viewportRef}
      className="relative h-screen w-full overflow-hidden select-none"
      data-testid="aura-nexus-plaza"
      onClick={handleFloorClick}
    >
      <ThemeBackdrop theme={theme} reducedMotion={reducedMotion} />

      {/* 2.5D Top-Down World Surface Layer */}
      <div
        ref={worldLayerRef}
        className="absolute top-0 left-0 will-change-transform"
        style={{ width: WORLD_WIDTH, height: WORLD_HEIGHT }}
      >
        {/* Isometric-Perspective Plaza Floor & Glowing Pathways */}
        <svg
          width={WORLD_WIDTH}
          height={WORLD_HEIGHT}
          viewBox={`0 0 ${WORLD_WIDTH} ${WORLD_HEIGHT}`}
          className="absolute inset-0 pointer-events-none"
        >
          <defs>
            <pattern id="nexus-grid" width="80" height="80" patternUnits="userSpaceOnUse">
              <path
                d="M 80 0 L 0 0 0 80"
                fill="none"
                stroke="var(--plaza-grid)"
                strokeWidth="1"
              />
            </pattern>
            <radialGradient id="plaza-center-glow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="var(--accent-primary)" stopOpacity="0.22" />
              <stop offset="65%" stopColor="var(--accent-secondary)" stopOpacity="0.06" />
              <stop offset="100%" stopColor="transparent" stopOpacity="0" />
            </radialGradient>
          </defs>

          {/* Outer Courtyard Ground */}
          <rect
            x="40"
            y="40"
            width={WORLD_WIDTH - 80}
            height={WORLD_HEIGHT - 80}
            rx="44"
            fill="var(--plaza-floor)"
            fillOpacity="0.82"
            stroke="var(--border-subtle)"
            strokeWidth="2"
          />
          <rect
            x="40"
            y="40"
            width={WORLD_WIDTH - 80}
            height={WORLD_HEIGHT - 80}
            rx="44"
            fill="url(#nexus-grid)"
          />

          {/* Central Aura Core Ring */}
          <circle cx={SPAWN_X} cy={SPAWN_Y} r="170" fill="url(#plaza-center-glow)" />
          <circle
            cx={SPAWN_X}
            cy={SPAWN_Y}
            r="105"
            fill="none"
            stroke="var(--accent-primary)"
            strokeWidth="1.5"
            strokeDasharray="10 8"
            opacity="0.5"
          />
          <circle
            cx={SPAWN_X}
            cy={SPAWN_Y}
            r="46"
            fill="var(--bg-surface)"
            stroke="var(--accent-secondary)"
            strokeWidth="2"
          />
          <polygon
            points={`${SPAWN_X},${SPAWN_Y - 22} ${SPAWN_X + 18},${SPAWN_Y} ${SPAWN_X},${SPAWN_Y + 22} ${SPAWN_X - 18},${SPAWN_Y}`}
            fill="var(--accent-primary)"
            opacity="0.75"
          />

          {/* Glowing Radiating Pathways to Each Landmark */}
          {PLAZA_LANDMARKS.map((lm) => (
            <g key={lm.id}>
              <line
                x1={SPAWN_X}
                y1={SPAWN_Y}
                x2={lm.x}
                y2={lm.y}
                stroke="var(--plaza-path)"
                strokeWidth="16"
                strokeLinecap="round"
                opacity="0.22"
              />
              <line
                x1={SPAWN_X}
                y1={SPAWN_Y}
                x2={lm.x}
                y2={lm.y}
                stroke="var(--accent-primary)"
                strokeWidth="2"
                strokeDasharray="8 10"
                opacity="0.65"
              />
            </g>
          ))}
        </svg>

        {/* Interactive 2.5D Landmarks */}
        {PLAZA_LANDMARKS.map((lm) => {
          const isNear = nearbyLandmark?.id === lm.id;
          return (
            <button
              key={lm.id}
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                soundEngine.playSfx('enter');
                onEnterDestination(lm.id);
              }}
              aria-label={`Enter ${lm.name}: ${lm.shortDesc}`}
              className="group absolute -translate-x-1/2 -translate-y-1/2 flex flex-col items-center cursor-pointer focus-visible:outline-none"
              style={{ left: lm.x, top: lm.y }}
            >
              {/* 2.5D Architectural Building SVG */}
              <div
                className={`relative transition-transform duration-200 ${
                  isNear ? 'scale-105' : 'group-hover:scale-105'
                }`}
              >
                <svg width="116" height="92" viewBox="0 0 116 92" aria-hidden="true">
                  <ellipse cx="58" cy="82" rx="44" ry="8" fill="rgba(0,0,0,0.5)" />
                  {/* Isometric Building Base */}
                  <polygon
                    points="20,42 58,24 96,42 96,74 58,86 20,74"
                    fill="var(--bg-surface)"
                    stroke={isNear ? 'var(--accent-primary)' : 'var(--border-strong)'}
                    strokeWidth={isNear ? '2.4' : '1.6'}
                  />
                  {/* Roof Facet */}
                  <polygon
                    points="20,42 58,24 96,42 58,58"
                    fill="var(--bg-surface-elevated)"
                    stroke="var(--accent-secondary)"
                    strokeWidth="1.2"
                  />
                  {/* Landmark Emblem Pillar */}
                  {lm.glyph === 'battle' && (
                    <polygon points="58,10 72,38 58,46 44,38" fill="#f97316" stroke="#fed7aa" strokeWidth="1.2" />
                  )}
                  {lm.glyph === 'economy' && (
                    <rect x="44" y="16" width="28" height="24" rx="4" fill="#22d3ee" fillOpacity="0.85" />
                  )}
                  {lm.glyph === 'archive' && (
                    <circle cx="58" cy="30" r="13" fill="#a855f7" fillOpacity="0.85" stroke="#f5d0fe" strokeWidth="1.4" />
                  )}
                  {lm.glyph === 'simulator' && (
                    <polygon points="58,14 74,36 42,36" fill="#38bdf8" fillOpacity="0.85" />
                  )}
                  {lm.glyph === 'vault' && (
                    <polygon points="58,14 70,28 58,42 46,28" fill="#fbbf24" fillOpacity="0.9" />
                  )}
                  {lm.glyph === 'plaza' && (
                    <rect x="46" y="18" width="24" height="22" rx="11" fill="var(--accent-primary)" fillOpacity="0.85" />
                  )}
                  {lm.glyph === 'avatar' && (
                    <circle cx="58" cy="29" r="12" fill="#e879f9" fillOpacity="0.85" />
                  )}
                  {/* Glowing Doorway */}
                  <rect
                    x="50"
                    y="62"
                    width="16"
                    height="20"
                    rx="3"
                    fill="var(--accent-primary)"
                    fillOpacity="0.75"
                  />
                </svg>
              </div>

              <div className="mt-1 px-3 py-1 rounded-lg bg-[var(--bg-panel)] border border-[var(--border-subtle)] text-center shadow-lg">
                <div className="font-display text-xs font-semibold text-[var(--text-primary)] whitespace-nowrap">
                  {lm.name}
                  {lm.id === 'battle' && activeBossesCount > 0 ? ` · ${activeBossesCount} Active` : ''}
                </div>
                <div className="text-[11px] text-[var(--text-muted)] whitespace-nowrap">
                  {lm.shortDesc}
                </div>
              </div>
            </button>
          );
        })}

        {/* Floating Companion Follower */}
        <div
          ref={companionWrapperRef}
          className="absolute top-0 left-0 pointer-events-none will-change-transform z-20"
        >
          <CompanionSvg
            config={companion}
            mood={avatarPose === 'idle' ? 'idle' : 'moving'}
            size={60}
            reducedMotion={reducedMotion}
          />
        </div>

        {/* Third-Person Player Avatar */}
        <div
          ref={playerWrapperRef}
          className="absolute top-0 left-0 pointer-events-none will-change-transform z-30"
        >
          <PlayerAvatarSvg
            config={avatar}
            pose={avatarPose}
            facing={facing}
            size={84}
            reducedMotion={reducedMotion}
          />
        </div>
      </div>

      {/* Proximity Contextual Interact Prompt */}
      {nearbyLandmark && (
        <div className="fixed bottom-24 left-1/2 -translate-x-1/2 z-40">
          <button
            type="button"
            onClick={() => {
              soundEngine.playSfx('enter');
              onEnterDestination(nearbyLandmark.id);
            }}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[var(--accent-primary)] text-slate-950 font-display font-semibold text-sm shadow-xl hover:brightness-110 cursor-pointer whitespace-nowrap"
          >
            <Compass className="w-4 h-4" />
            <span>[E] Enter {nearbyLandmark.name}</span>
          </button>
        </div>
      )}

      {/* Mobile Touch Virtual Joystick (compact bottom-left) */}
      <div className="fixed bottom-16 left-3 z-40 md:hidden">
        <div
          role="application"
          aria-label="Virtual movement joystick"
          className="relative w-20 h-20 rounded-full border border-[var(--border-strong)] bg-[var(--bg-panel)] touch-none flex items-center justify-center"
          onPointerDown={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            joyBaseRef.current = {
              cx: rect.left + rect.width / 2,
              cy: rect.top + rect.height / 2,
            };
            (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
          }}
          onPointerMove={(e) => {
            if (!joyBaseRef.current) return;
            const dx = e.clientX - joyBaseRef.current.cx;
            const dy = e.clientY - joyBaseRef.current.cy;
            const maxR = 26;
            const dist = Math.hypot(dx, dy);
            const scale = dist > maxR ? maxR / dist : 1;
            const ox = dx * scale;
            const oy = dy * scale;
            setJoyOffset({ x: ox, y: oy });
            joyVecRef.current = { dx: ox / maxR, dy: oy / maxR };
          }}
          onPointerUp={() => {
            joyBaseRef.current = null;
            setJoyOffset({ x: 0, y: 0 });
            joyVecRef.current = { dx: 0, dy: 0 };
          }}
          onPointerCancel={() => {
            joyBaseRef.current = null;
            setJoyOffset({ x: 0, y: 0 });
            joyVecRef.current = { dx: 0, dy: 0 };
          }}
        >
          <div
            className="w-8 h-8 rounded-full bg-[var(--accent-primary)] opacity-85 pointer-events-none"
            style={{ transform: `translate(${joyOffset.x}px, ${joyOffset.y}px)` }}
          />
        </div>
      </div>
    </div>
  );
}
