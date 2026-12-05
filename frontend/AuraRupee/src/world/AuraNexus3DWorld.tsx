import { Component, Suspense, useMemo, useRef, useState, type ReactNode } from 'react';
import { Canvas } from '@react-three/fiber';
import * as THREE from 'three';
import { Compass, Layers } from 'lucide-react';
import type {
  AvatarConfig,
  CompanionConfig,
  DestinationId,
  ThemeId,
} from '../types/aurarupee';
import { useWorldStore } from '../store/worldStore';
import { probeWebGLCapabilities } from './webglUtils';
import { PlazaEnvironment3D } from './PlazaEnvironment3D';
import { PlazaBuildings3D } from './PlazaBuildings3D';
import { SoftwareGlPacer, ThirdPersonPlayerRig } from './ThirdPersonPlayerRig';
import { AuraNexusPlaza } from '../components/world/AuraNexusPlaza';
import { soundEngine } from '../audio/soundEngine';

interface ErrorBoundaryProps {
  onError: () => void;
  children: ReactNode;
}

class WebGLErrorBoundary extends Component<ErrorBoundaryProps, { hasError: boolean }> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch() {
    this.props.onError();
  }

  render() {
    if (this.state.hasError) return null;
    return this.props.children;
  }
}

interface AuraNexus3DWorldProps {
  theme: ThemeId;
  reducedMotion: boolean;
  avatar: AvatarConfig;
  companion: CompanionConfig;
  activeBossesCount: number;
  onEnterDestination: (dest: DestinationId) => void;
}

export function AuraNexus3DWorld({
  theme,
  reducedMotion,
  avatar,
  companion,
  activeBossesCount,
  onEnterDestination,
}: AuraNexus3DWorldProps) {
  const probe = useMemo(() => probeWebGLCapabilities(), []);
  const webglFailed = useWorldStore((s) => s.webglFailed);
  const prefer2DFallback = useWorldStore((s) => s.prefer2DFallback);
  const nearbyBuilding = useWorldStore((s) => s.nearbyBuilding);
  const setWebglFailed = useWorldStore((s) => s.setWebglFailed);
  const setPrefer2DFallback = useWorldStore((s) => s.setPrefer2DFallback);
  const setJoyInput = useWorldStore((s) => s.setJoyInput);

  const [joyOffset, setJoyOffset] = useState({ x: 0, y: 0 });
  const joyBaseRef = useRef<{ cx: number; cy: number } | null>(null);

  const use2DFallback = !probe.supported || webglFailed || prefer2DFallback;

  if (use2DFallback) {
    return (
      <div className="relative h-screen w-full" data-world-mode="2d-fallback">
        <AuraNexusPlaza
          theme={theme}
          reducedMotion={reducedMotion}
          avatar={avatar}
          companion={companion}
          activeBossesCount={activeBossesCount}
          onEnterDestination={onEnterDestination}
        />
        {probe.supported && !webglFailed && (
          <button
            type="button"
            onClick={() => {
              soundEngine.playSfx('click');
              setPrefer2DFallback(false);
            }}
            className="fixed bottom-16 right-4 z-50 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer"
          >
            <Layers className="w-3.5 h-3.5 text-[var(--accent-primary)]" />
            <span>Switch to 3D Plaza</span>
          </button>
        )}
      </div>
    );
  }

  return (
    <div
      className="relative h-screen w-full overflow-hidden select-none"
      data-world-mode="3d"
      data-testid="aura-nexus-plaza-3d"
    >
      {/* Isolated WebGL Container (No backdrop-blur overlays above canvas) */}
      <div className="absolute inset-0">
        <WebGLErrorBoundary onError={() => setWebglFailed(true)}>
          <Canvas
            frameloop={probe.isSoftwareGl || reducedMotion ? 'demand' : 'always'}
            dpr={probe.isSoftwareGl ? 1 : [1, 2]}
            shadows={!probe.isSoftwareGl}
            camera={{ fov: 52, near: 0.2, far: 180, position: [0, 6.8, 16.5] }}
            gl={{
              antialias: !probe.isSoftwareGl,
              powerPreference: 'high-performance',
              toneMapping: THREE.ACESFilmicToneMapping,
              toneMappingExposure: 1.1,
            }}
            onCreated={({ gl }) => {
              gl.outputColorSpace = THREE.SRGBColorSpace;
            }}
          >
            <Suspense fallback={null}>
              <SoftwareGlPacer
                isSoftwareGl={probe.isSoftwareGl}
                reducedMotion={reducedMotion}
              />
              <PlazaEnvironment3D
                theme={theme}
                isSoftwareGl={probe.isSoftwareGl}
                reducedMotion={reducedMotion}
              />
              <PlazaBuildings3D
                theme={theme}
                activeBossesCount={activeBossesCount}
                reducedMotion={reducedMotion}
                onEnterDestination={onEnterDestination}
              />
              <ThirdPersonPlayerRig
                avatar={avatar}
                companion={companion}
                reducedMotion={reducedMotion}
                isSoftwareGl={probe.isSoftwareGl}
                onEnterDestination={onEnterDestination}
              />
            </Suspense>
          </Canvas>
        </WebGLErrorBoundary>
      </div>

      {/* Proximity Contextual Interact Prompt */}
      {nearbyBuilding && (
        <div className="fixed bottom-24 left-1/2 -translate-x-1/2 z-40">
          <button
            type="button"
            onClick={() => {
              soundEngine.playSfx('enter');
              onEnterDestination(nearbyBuilding.id);
            }}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[var(--accent-primary)] text-slate-950 font-display font-semibold text-sm shadow-xl hover:brightness-110 cursor-pointer whitespace-nowrap"
          >
            <Compass className="w-4 h-4" />
            <span>[E] Enter {nearbyBuilding.name}</span>
          </button>
        </div>
      )}

      {/* Compact Desktop Controls Legend + 2.5D Fallback Switch */}
      <div className="pointer-events-none fixed bottom-16 right-4 z-40 flex items-center gap-2">
        <span className="hidden md:inline-block px-3 py-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[11px] text-[var(--text-muted)]">
          WASD Move · Drag Orbit · Scroll Zoom · E Enter
        </span>
        <button
          type="button"
          onClick={() => {
            soundEngine.playSfx('click');
            setPrefer2DFallback(true);
          }}
          aria-label="Switch to 2.5D Plaza view"
          className="pointer-events-auto inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent-primary)] cursor-pointer"
        >
          <Layers className="w-3.5 h-3.5 text-[var(--accent-secondary)]" />
          <span>2.5D View</span>
        </button>
      </div>

      {/* Mobile Touch Virtual Joystick */}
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
            setJoyInput(ox / maxR, oy / maxR);
          }}
          onPointerUp={() => {
            joyBaseRef.current = null;
            setJoyOffset({ x: 0, y: 0 });
            setJoyInput(0, 0);
          }}
          onPointerCancel={() => {
            joyBaseRef.current = null;
            setJoyOffset({ x: 0, y: 0 });
            setJoyInput(0, 0);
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
