import { useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import type { ThemeId } from '../types/aurarupee';
import { PLAZA_BUILDINGS_3D, PLAZA_RADIUS } from './collision';
import { createPlazaFloorTexture, THEME_3D_PALETTES } from './webglUtils';

interface PlazaEnvironment3DProps {
  theme: ThemeId;
  isSoftwareGl: boolean;
  reducedMotion: boolean;
}

const OUTER_PYLONS = Array.from({ length: 14 }, (_, idx) => {
  const angle = (idx / 14) * Math.PI * 2 + 0.22;
  const dist = idx % 2 === 0 ? 44 : 52;
  return {
    x: Math.cos(angle) * dist,
    z: Math.sin(angle) * dist,
    height: idx % 3 === 0 ? 18 : idx % 2 === 0 ? 13 : 9,
    width: idx % 2 === 0 ? 2.4 : 1.7,
    angle,
  };
});

export function PlazaEnvironment3D({
  theme,
  isSoftwareGl,
  reducedMotion,
}: PlazaEnvironment3DProps) {
  const palette = THEME_3D_PALETTES[theme];
  const { gl, scene } = useThree();

  const crystalRef = useRef<THREE.Mesh | null>(null);
  const ringARef = useRef<THREE.Mesh | null>(null);
  const ringBRef = useRef<THREE.Mesh | null>(null);
  const pylonMeshRef = useRef<THREE.InstancedMesh | null>(null);

  // Studio Environment Reflection (RoomEnvironment)
  useEffect(() => {
    const pmremGenerator = new THREE.PMREMGenerator(gl);
    const roomEnv = new RoomEnvironment();
    const renderTarget = pmremGenerator.fromScene(roomEnv, 0.04);
    scene.environment = renderTarget.texture;
    roomEnv.dispose();
    pmremGenerator.dispose();

    return () => {
      renderTarget.dispose();
      scene.environment = null;
    };
  }, [gl, scene]);

  // Procedural Crisp Plaza Grid Texture
  const floorTex = useMemo(() => {
    const maxAniso = gl.capabilities.getMaxAnisotropy();
    return createPlazaFloorTexture(
      palette.plazaHex,
      palette.gridHex,
      palette.accentPrimary,
      maxAniso
    );
  }, [gl, palette.plazaHex, palette.gridHex, palette.accentPrimary]);

  useEffect(() => {
    return () => {
      floorTex.dispose();
    };
  }, [floorTex]);

  // Populate instanced perimeter skyline monoliths cleanly
  useEffect(() => {
    const mesh = pylonMeshRef.current;
    if (!mesh) return;
    const dummy = new THREE.Object3D();
    OUTER_PYLONS.forEach((p, idx) => {
      dummy.position.set(p.x, p.height / 2, p.z);
      dummy.rotation.set(0, -p.angle, 0);
      dummy.scale.set(p.width, p.height, p.width);
      dummy.updateMatrix();
      mesh.setMatrixAt(idx, dummy.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [theme]);

  useFrame(({ clock }) => {
    if (reducedMotion) return;
    const t = clock.getElapsedTime();
    if (crystalRef.current) {
      crystalRef.current.rotation.y = t * 0.65;
      crystalRef.current.position.y = 4.5 + Math.sin(t * 1.8) * 0.25;
    }
    if (ringARef.current) {
      ringARef.current.rotation.z = t * 0.45;
      ringARef.current.rotation.x = Math.PI / 2.4 + Math.sin(t * 0.8) * 0.08;
    }
    if (ringBRef.current) {
      ringBRef.current.rotation.z = -t * 0.35;
    }
  });

  return (
    <group name="aura-nexus-environment">
      {/* Horizon-matched Sky & Exponential Fog */}
      <color attach="background" args={[palette.skyHex]} />
      <fogExp2 attach="fog" args={[palette.fogHex, 0.011]} />

      {/* Balanced 3-Point Warm/Cool Lighting Rig */}
      <hemisphereLight args={[palette.hemiSkyHex, palette.hemiGroundHex, 0.85]} />
      <directionalLight
        position={[24, 34, 20]}
        intensity={1.75}
        color={palette.keyLightHex}
        castShadow={!isSoftwareGl}
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
        shadow-camera-near={2}
        shadow-camera-far={95}
        shadow-camera-left={-36}
        shadow-camera-right={36}
        shadow-camera-top={36}
        shadow-camera-bottom={-36}
        shadow-bias={-0.0005}
        shadow-normalBias={0.02}
      />
      <directionalLight
        position={[-22, 16, -24]}
        intensity={0.65}
        color={palette.accentSecondary}
      />

      {/* Extended Horizon Ground Plane (never boxed inside indoor walls) */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow>
        <circleGeometry args={[125, 48]} />
        <meshStandardMaterial color={palette.groundHex} roughness={0.92} metalness={0.08} />
      </mesh>

      {/* Main Textured Aura Nexus Plaza Courtyard */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
        <circleGeometry args={[PLAZA_RADIUS + 1.2, 64]} />
        <meshStandardMaterial map={floorTex} color="#ffffff" roughness={0.76} metalness={0.22} />
      </mesh>

      {/* Glowing Outer Plaza Perimeter Ring */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.025, 0]}>
        <ringGeometry args={[PLAZA_RADIUS - 0.15, PLAZA_RADIUS + 0.35, 64]} />
        <meshBasicMaterial
          color={palette.accentPrimary}
          transparent
          opacity={0.75}
          polygonOffset
          polygonOffsetFactor={-1}
          polygonOffsetUnits={-1}
        />
      </mesh>

      {/* Radiating Glowing Walkways from Central Core to Each Building */}
      {PLAZA_BUILDINGS_3D.map((b) => {
        const len = Math.hypot(b.x, b.z);
        const angle = Math.atan2(b.x, b.z);
        return (
          <mesh
            key={b.id}
            position={[b.x * 0.5, 0.022, b.z * 0.5]}
            rotation={[-Math.PI / 2, 0, angle]}
            receiveShadow
          >
            <planeGeometry args={[2.2, len - 2.6]} />
            <meshStandardMaterial
              color={palette.plazaHex}
              emissive={b.accentHex}
              emissiveIntensity={0.22}
              roughness={0.5}
              polygonOffset
              polygonOffsetFactor={-1}
              polygonOffsetUnits={-1}
            />
          </mesh>
        );
      })}

      {/* Central Aura Nexus Spire Monument (Composite 6-Part Mesh) */}
      <group position={[0, 0, 0]} name="central-aura-spire">
        {/* Stepped Base Plinth */}
        <mesh position={[0, 0.25, 0]} receiveShadow castShadow>
          <cylinderGeometry args={[2.3, 2.7, 0.5, 8]} />
          <meshStandardMaterial color="#141129" roughness={0.6} metalness={0.4} />
        </mesh>
        <mesh position={[0, 0.72, 0]} receiveShadow castShadow>
          <cylinderGeometry args={[1.45, 1.85, 0.5, 8]} />
          <meshStandardMaterial color="#1f1b42" roughness={0.45} metalness={0.55} />
        </mesh>
        {/* Glowing Trim Collar */}
        <mesh position={[0, 0.99, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[1.48, 0.06, 8, 24]} />
          <meshStandardMaterial
            color={palette.accentPrimary}
            emissive={palette.accentPrimary}
            emissiveIntensity={0.95}
            roughness={0.2}
          />
        </mesh>
        {/* Pillar Pedestal */}
        <mesh position={[0, 1.9, 0]} castShadow>
          <cylinderGeometry args={[0.55, 0.95, 1.9, 6]} />
          <meshStandardMaterial color="#0f172a" roughness={0.35} metalness={0.75} />
        </mesh>
        {/* Levitating Central Aura Crystal */}
        <mesh ref={crystalRef} position={[0, 4.5, 0]} castShadow>
          <octahedronGeometry args={[1.05, 0]} />
          <meshStandardMaterial
            color={palette.accentPrimary}
            emissive={palette.accentPrimary}
            emissiveIntensity={0.75}
            roughness={0.14}
            metalness={0.65}
          />
        </mesh>
        {/* Counter-Rotating Arcane Rings */}
        <mesh ref={ringARef} position={[0, 4.5, 0]} rotation={[Math.PI / 2.4, 0, 0]}>
          <torusGeometry args={[1.75, 0.045, 8, 36]} />
          <meshStandardMaterial
            color={palette.accentSecondary}
            emissive={palette.accentSecondary}
            emissiveIntensity={0.8}
            roughness={0.2}
          />
        </mesh>
        <mesh ref={ringBRef} position={[0, 4.5, 0]} rotation={[-Math.PI / 3, 0.4, 0]}>
          <torusGeometry args={[2.15, 0.035, 8, 36]} />
          <meshStandardMaterial
            color={palette.accentPrimary}
            emissive={palette.accentPrimary}
            emissiveIntensity={0.7}
            roughness={0.2}
          />
        </mesh>
      </group>

      {/* Instanced Distant Skyline Monoliths Framing the Horizon */}
      <instancedMesh ref={pylonMeshRef} args={[undefined, undefined, OUTER_PYLONS.length]}>
        <boxGeometry args={[1, 1, 1]} />
        <meshStandardMaterial
          color="#131026"
          emissive={palette.accentSecondary}
          emissiveIntensity={0.14}
          roughness={0.6}
          metalness={0.45}
        />
      </instancedMesh>
    </group>
  );
}
