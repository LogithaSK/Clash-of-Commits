import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import type { CompanionConfig } from '../types/aurarupee';
import { getCompanionTarget } from '../world/collision';
import { createContactShadowTexture } from '../world/webglUtils';

interface Companion3DProps {
  config: CompanionConfig;
  playerGroupRef: React.RefObject<THREE.Group | null>;
  initialSpawn: { x: number; z: number; yaw: number };
  reducedMotion: boolean;
}

export function Companion3D({
  config,
  playerGroupRef,
  initialSpawn,
  reducedMotion,
}: Companion3DProps) {
  const initialTarget = useMemo(
    () => getCompanionTarget(initialSpawn.x, initialSpawn.z, initialSpawn.yaw, 0),
    [initialSpawn.x, initialSpawn.z, initialSpawn.yaw]
  );

  const rootRef = useRef<THREE.Group | null>(null);
  const wispBodyRef = useRef<THREE.Group | null>(null);
  const shadowRef = useRef<THREE.Mesh | null>(null);
  const haloRef = useRef<THREE.Mesh | null>(null);

  const shadowTex = useMemo(() => createContactShadowTexture(), []);
  useEffect(() => () => shadowTex.dispose(), [shadowTex]);

  useFrame(({ clock }, delta) => {
    const dt = Math.min(delta, 0.1);
    const t = clock.getElapsedTime();
    const player = playerGroupRef.current;
    const root = rootRef.current;
    if (!player || !root) return;

    const target = getCompanionTarget(
      player.position.x,
      player.position.z,
      player.rotation.y,
      reducedMotion ? 0 : t
    );

    const distSq =
      (root.position.x - target.x) ** 2 + (root.position.z - target.z) ** 2;
    if (distSq > 144) {
      // Snap near player after fast-travel teleport
      root.position.set(target.x, target.y, target.z);
    } else {
      root.position.x = THREE.MathUtils.damp(root.position.x, target.x, 7, dt);
      root.position.y = THREE.MathUtils.damp(root.position.y, target.y, 7, dt);
      root.position.z = THREE.MathUtils.damp(root.position.z, target.z, 7, dt);
    }

    root.rotation.y = THREE.MathUtils.damp(root.rotation.y, player.rotation.y, 6, dt);

    if (shadowRef.current) {
      // Keep contact shadow anchored on the ground directly beneath the floating wisp
      shadowRef.current.position.set(root.position.x, 0.02, root.position.z);
    }

    if (haloRef.current && !reducedMotion) {
      haloRef.current.rotation.z = t * 1.4;
    }
  });

  return (
    <>
      {/* Grounded Shadow Beneath Floating Crystal Wisp */}
      <mesh
        ref={shadowRef}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[initialTarget.x, 0.02, initialTarget.z]}
      >
        <circleGeometry args={[0.38, 16]} />
        <meshBasicMaterial map={shadowTex} transparent depthWrite={false} opacity={0.58} />
      </mesh>

      <group
        ref={rootRef}
        position={[initialTarget.x, initialTarget.y, initialTarget.z]}
        name="companion-wisp"
      >
        <group ref={wispBodyRef}>
          {/* Faceted Astral Crystal Orb */}
          <mesh castShadow>
            <icosahedronGeometry args={[0.28, 1]} />
            <meshStandardMaterial
              color={config.bodyColor}
              emissive={config.bodyColor}
              emissiveIntensity={0.35}
              roughness={0.18}
              metalness={0.45}
            />
          </mesh>

          {/* Expressive Glowing Eyes */}
          <mesh position={[-0.09, 0.04, 0.24]}>
            <sphereGeometry args={[0.042, 10, 10]} />
            <meshBasicMaterial color={config.eyeColor} />
          </mesh>
          <mesh position={[0.09, 0.04, 0.24]}>
            <sphereGeometry args={[0.042, 10, 10]} />
            <meshBasicMaterial color={config.eyeColor} />
          </mesh>

          {/* Twin Translucent Crystal Wings */}
          <mesh position={[-0.34, 0.06, -0.06]} rotation={[0.2, 0.3, 0.55]}>
            <octahedronGeometry args={[0.16, 0]} />
            <meshStandardMaterial
              color="#e0f2fe"
              emissive={config.bodyColor}
              emissiveIntensity={0.25}
              transparent
              opacity={0.78}
              roughness={0.15}
            />
          </mesh>
          <mesh position={[0.34, 0.06, -0.06]} rotation={[0.2, -0.3, -0.55]}>
            <octahedronGeometry args={[0.16, 0]} />
            <meshStandardMaterial
              color="#e0f2fe"
              emissive={config.bodyColor}
              emissiveIntensity={0.25}
              transparent
              opacity={0.78}
              roughness={0.15}
            />
          </mesh>

          {/* Flame Tail Cone */}
          <mesh position={[0, -0.3, -0.05]} rotation={[Math.PI, 0, 0]}>
            <coneGeometry args={[0.11, 0.22, 8]} />
            <meshStandardMaterial color={config.bodyColor} emissive={config.bodyColor} emissiveIntensity={0.5} roughness={0.3} />
          </mesh>

          {/* Aura Halo / Prism */}
          {config.auraEffect === 'halo' && (
            <mesh ref={haloRef} position={[0, 0.42, 0]} rotation={[Math.PI / 2, 0, 0]}>
              <torusGeometry args={[0.22, 0.025, 8, 24]} />
              <meshBasicMaterial color={config.eyeColor} />
            </mesh>
          )}
          {config.auraEffect === 'prism' && (
            <mesh ref={haloRef} rotation={[0.6, 0.4, 0]}>
              <torusGeometry args={[0.42, 0.018, 6, 4]} />
              <meshBasicMaterial color={config.eyeColor} />
            </mesh>
          )}

          {/* Optional Accessory */}
          {config.accessory === 'star-crown' && (
            <mesh position={[0, 0.34, 0]}>
              <cylinderGeometry args={[0.12, 0.09, 0.08, 5]} />
              <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.4} metalness={0.8} roughness={0.2} />
            </mesh>
          )}
          {config.accessory === 'mini-visor' && (
            <mesh position={[0, 0.04, 0.24]}>
              <boxGeometry args={[0.32, 0.09, 0.06]} />
              <meshStandardMaterial color={config.eyeColor} emissive={config.eyeColor} emissiveIntensity={0.6} transparent opacity={0.65} />
            </mesh>
          )}
          {config.accessory === 'ribbon' && (
            <mesh position={[0, -0.22, 0.21]}>
              <boxGeometry args={[0.18, 0.07, 0.05]} />
              <meshStandardMaterial color="#f472b6" roughness={0.4} />
            </mesh>
          )}
        </group>
      </group>
    </>
  );
}
