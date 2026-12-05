import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import type { AvatarConfig, AvatarPose } from '../types/aurarupee';
import { createContactShadowTexture } from '../world/webglUtils';

interface Explorer3DProps {
  config: AvatarConfig;
  pose: AvatarPose;
  reducedMotion: boolean;
}

export function Explorer3D({ config, pose, reducedMotion }: Explorer3DProps) {
  const bodyGroupRef = useRef<THREE.Group | null>(null);
  const leftLegRef = useRef<THREE.Group | null>(null);
  const rightLegRef = useRef<THREE.Group | null>(null);
  const leftArmRef = useRef<THREE.Group | null>(null);
  const rightArmRef = useRef<THREE.Group | null>(null);
  const auraRingRef = useRef<THREE.Mesh | null>(null);

  const shadowTex = useMemo(() => createContactShadowTexture(), []);
  useEffect(() => () => shadowTex.dispose(), [shadowTex]);

  const trimColor =
    config.template === 'vanguard'
      ? '#22d3ee'
      : config.template === 'scholar'
        ? '#fbbf24'
        : '#e879f9';

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (reducedMotion) {
      if (leftLegRef.current) leftLegRef.current.rotation.x = 0;
      if (rightLegRef.current) rightLegRef.current.rotation.x = 0;
      if (leftArmRef.current) leftArmRef.current.rotation.x = 0;
      if (rightArmRef.current) rightArmRef.current.rotation.x = 0;
      if (bodyGroupRef.current) bodyGroupRef.current.position.y = 0;
      return;
    }

    const moving = pose === 'walking' || pose === 'running';
    const freq = pose === 'running' ? 11 : 7;
    const amp = pose === 'running' ? 0.65 : 0.42;

    if (moving) {
      const swing = Math.sin(t * freq) * amp;
      if (leftLegRef.current) leftLegRef.current.rotation.x = swing;
      if (rightLegRef.current) rightLegRef.current.rotation.x = -swing;
      if (leftArmRef.current) leftArmRef.current.rotation.x = -swing * 0.75;
      if (rightArmRef.current) rightArmRef.current.rotation.x = swing * 0.75;
      if (bodyGroupRef.current) {
        bodyGroupRef.current.position.y = Math.abs(Math.sin(t * freq)) * 0.08;
      }
    } else {
      if (leftLegRef.current) leftLegRef.current.rotation.x = THREE.MathUtils.lerp(leftLegRef.current.rotation.x, 0, 0.2);
      if (rightLegRef.current) rightLegRef.current.rotation.x = THREE.MathUtils.lerp(rightLegRef.current.rotation.x, 0, 0.2);
      if (leftArmRef.current) leftArmRef.current.rotation.x = THREE.MathUtils.lerp(leftArmRef.current.rotation.x, 0, 0.2);
      if (rightArmRef.current) rightArmRef.current.rotation.x = THREE.MathUtils.lerp(rightArmRef.current.rotation.x, 0, 0.2);
      if (bodyGroupRef.current) {
        bodyGroupRef.current.position.y = Math.sin(t * 2.2) * 0.025;
      }
    }

    if (auraRingRef.current) {
      auraRingRef.current.rotation.z = t * 0.7;
    }
  });

  return (
    <group name="explorer-root">
      {/* Grounded Soft Contact Shadow Disc */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
        <circleGeometry args={[0.72, 24]} />
        <meshBasicMaterial map={shadowTex} transparent depthWrite={false} opacity={0.75} />
      </mesh>

      {/* Optional Aura Ring Effect */}
      {config.auraEffect !== 'none' && (
        <mesh ref={auraRingRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.035, 0]}>
          <ringGeometry args={[0.72, 0.86, 32]} />
          <meshBasicMaterial color={trimColor} transparent opacity={0.65} side={THREE.DoubleSide} />
        </mesh>
      )}

      {/* Animated Composite Explorer Rig (Bottom-Center Pivot at y = 0) */}
      <group ref={bodyGroupRef}>
        {/* Left Leg & Knee Boot */}
        <group ref={leftLegRef} position={[-0.18, 0.62, 0]}>
          <mesh position={[0, -0.22, 0]} castShadow>
            <cylinderGeometry args={[0.1, 0.09, 0.42, 12]} />
            <meshStandardMaterial color="#1e293b" roughness={0.65} metalness={0.2} />
          </mesh>
          <mesh position={[0, -0.46, 0.03]} castShadow>
            <boxGeometry args={[0.19, 0.24, 0.28]} />
            <meshStandardMaterial color="#0f172a" roughness={0.35} metalness={0.5} />
          </mesh>
          <mesh position={[0, -0.56, 0.04]}>
            <boxGeometry args={[0.2, 0.05, 0.29]} />
            <meshStandardMaterial color={trimColor} emissive={trimColor} emissiveIntensity={0.65} roughness={0.2} />
          </mesh>
        </group>

        {/* Right Leg & Knee Boot */}
        <group ref={rightLegRef} position={[0.18, 0.62, 0]}>
          <mesh position={[0, -0.22, 0]} castShadow>
            <cylinderGeometry args={[0.1, 0.09, 0.42, 12]} />
            <meshStandardMaterial color="#1e293b" roughness={0.65} metalness={0.2} />
          </mesh>
          <mesh position={[0, -0.46, 0.03]} castShadow>
            <boxGeometry args={[0.19, 0.24, 0.28]} />
            <meshStandardMaterial color="#0f172a" roughness={0.35} metalness={0.5} />
          </mesh>
          <mesh position={[0, -0.56, 0.04]}>
            <boxGeometry args={[0.2, 0.05, 0.29]} />
            <meshStandardMaterial color={trimColor} emissive={trimColor} emissiveIntensity={0.65} roughness={0.2} />
          </mesh>
        </group>

        {/* Futuristic Flared Coat Torso */}
        <mesh position={[0, 1.0, 0]} castShadow>
          <cylinderGeometry args={[0.27, 0.37, 0.72, 16]} />
          <meshStandardMaterial color={config.outfitColor} roughness={0.52} metalness={0.22} />
        </mesh>

        {/* Glowing Core Emblem on Chest */}
        <mesh position={[0, 1.12, 0.28]} rotation={[0, 0, Math.PI / 4]}>
          <boxGeometry args={[0.12, 0.12, 0.05]} />
          <meshStandardMaterial color={trimColor} emissive={trimColor} emissiveIntensity={0.9} roughness={0.18} />
        </mesh>

        {/* Collar / Cape Scarf */}
        <mesh position={[0, 1.33, -0.05]} rotation={[0.18, 0, 0]} castShadow>
          <torusGeometry args={[0.24, 0.07, 10, 20]} />
          <meshStandardMaterial color={trimColor} roughness={0.4} metalness={0.35} />
        </mesh>
        {config.template === 'phantom' && (
          <mesh position={[0, 0.96, -0.26]} rotation={[0.15, 0, 0]} castShadow>
            <boxGeometry args={[0.52, 0.7, 0.06]} />
            <meshStandardMaterial color="#1e1b4b" roughness={0.7} />
          </mesh>
        )}

        {/* Left & Right Arms + Gauntlets */}
        <group ref={leftArmRef} position={[-0.36, 1.26, 0]}>
          <mesh position={[0, -0.22, 0]} castShadow>
            <cylinderGeometry args={[0.075, 0.085, 0.46, 10]} />
            <meshStandardMaterial color={config.outfitColor} roughness={0.55} />
          </mesh>
          <mesh position={[0, -0.45, 0]}>
            <sphereGeometry args={[0.08, 12, 12]} />
            <meshStandardMaterial color={config.skinTone} roughness={0.6} />
          </mesh>
        </group>

        <group ref={rightArmRef} position={[0.36, 1.26, 0]}>
          <mesh position={[0, -0.22, 0]} castShadow>
            <cylinderGeometry args={[0.075, 0.085, 0.46, 10]} />
            <meshStandardMaterial color={config.outfitColor} roughness={0.55} />
          </mesh>
          <mesh position={[0, -0.45, 0]}>
            <sphereGeometry args={[0.08, 12, 12]} />
            <meshStandardMaterial color={config.skinTone} roughness={0.6} />
          </mesh>
        </group>

        {/* Head, Anime Eyes & Hair */}
        <group position={[0, 1.62, 0]}>
          <mesh castShadow>
            <sphereGeometry args={[0.26, 18, 18]} />
            <meshStandardMaterial color={config.skinTone} roughness={0.65} />
          </mesh>

          {/* Expressive Eyes (+Z Front) */}
          <mesh position={[-0.09, 0.02, 0.23]}>
            <sphereGeometry args={[0.036, 10, 10]} />
            <meshStandardMaterial color="#0f172a" roughness={0.15} />
          </mesh>
          <mesh position={[0.09, 0.02, 0.23]}>
            <sphereGeometry args={[0.036, 10, 10]} />
            <meshStandardMaterial color="#0f172a" roughness={0.15} />
          </mesh>
          <mesh position={[-0.09, 0.03, 0.255]}>
            <sphereGeometry args={[0.015, 8, 8]} />
            <meshBasicMaterial color={trimColor} />
          </mesh>
          <mesh position={[0.09, 0.03, 0.255]}>
            <sphereGeometry args={[0.015, 8, 8]} />
            <meshBasicMaterial color={trimColor} />
          </mesh>

          {/* Hair Dome & Stylized Spikes/Crest */}
          <mesh position={[0, 0.08, -0.04]} castShadow>
            <sphereGeometry args={[0.275, 16, 14, 0, Math.PI * 2, 0, Math.PI * 0.62]} />
            <meshStandardMaterial color={config.hairColor} roughness={0.48} metalness={0.15} />
          </mesh>
          {config.hairStyle === 'spiky' && (
            <>
              <mesh position={[-0.14, 0.28, 0.04]} rotation={[0.2, 0, 0.45]}>
                <coneGeometry args={[0.08, 0.22, 6]} />
                <meshStandardMaterial color={config.hairColor} roughness={0.45} />
              </mesh>
              <mesh position={[0.14, 0.28, 0.04]} rotation={[0.2, 0, -0.45]}>
                <coneGeometry args={[0.08, 0.22, 6]} />
                <meshStandardMaterial color={config.hairColor} roughness={0.45} />
              </mesh>
              <mesh position={[0, 0.33, 0.02]} rotation={[0.15, 0, 0]}>
                <coneGeometry args={[0.09, 0.26, 6]} />
                <meshStandardMaterial color={config.hairColor} roughness={0.45} />
              </mesh>
            </>
          )}

          {/* Accessories */}
          {config.accessory === 'visor' && (
            <mesh position={[0, 0.03, 0.235]}>
              <boxGeometry args={[0.36, 0.09, 0.08]} />
              <meshStandardMaterial color={trimColor} emissive={trimColor} emissiveIntensity={0.6} transparent opacity={0.75} roughness={0.12} />
            </mesh>
          )}
          {config.accessory === 'headset' && (
            <group>
              <mesh position={[0, 0.06, 0]} rotation={[0, Math.PI / 2, 0]}>
                <torusGeometry args={[0.28, 0.025, 8, 20, Math.PI]} />
                <meshStandardMaterial color="#e2e8f0" roughness={0.25} metalness={0.7} />
              </mesh>
              <mesh position={[-0.27, 0.02, 0]}>
                <cylinderGeometry args={[0.065, 0.065, 0.05, 12]} />
                <meshStandardMaterial color={trimColor} emissive={trimColor} emissiveIntensity={0.5} roughness={0.2} />
              </mesh>
              <mesh position={[0.27, 0.02, 0]}>
                <cylinderGeometry args={[0.065, 0.065, 0.05, 12]} />
                <meshStandardMaterial color={trimColor} emissive={trimColor} emissiveIntensity={0.5} roughness={0.2} />
              </mesh>
            </group>
          )}
          {config.accessory === 'crown' && (
            <mesh position={[0, 0.32, 0]}>
              <cylinderGeometry args={[0.15, 0.12, 0.1, 6]} />
              <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.35} roughness={0.2} metalness={0.85} />
            </mesh>
          )}
        </group>
      </group>
    </group>
  );
}
