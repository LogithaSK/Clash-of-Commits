import { useEffect, useMemo, useRef, useState } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import type { DestinationId, ThemeId } from '../types/aurarupee';
import { PLAZA_BUILDINGS_3D, type BuildingZone } from './collision';
import { useWorldStore } from '../store/worldStore';
import { createBuildingSignTexture, THEME_3D_PALETTES } from './webglUtils';
import { soundEngine } from '../audio/soundEngine';

interface PlazaBuildings3DProps {
  theme: ThemeId;
  activeBossesCount: number;
  reducedMotion: boolean;
  onEnterDestination: (dest: DestinationId) => void;
}

function BuildingLandmarkMesh({
  building,
  theme,
  activeBossesCount,
  isNear,
  reducedMotion,
  onSelect,
}: {
  building: BuildingZone;
  theme: ThemeId;
  activeBossesCount: number;
  isNear: boolean;
  reducedMotion: boolean;
  onSelect: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const beaconRef = useRef<THREE.Mesh | null>(null);
  const palette = THEME_3D_PALETTES[theme];
  const { gl } = useThree();

  // Face directly toward the central Aura Spire at (0, 0)
  const facingYaw = Math.atan2(-building.x, -building.z);
  const highlighted = isNear || hovered;

  const titleLabel =
    building.id === 'battle' && activeBossesCount > 0
      ? `${building.name} · ${activeBossesCount} Active`
      : building.name;

  const signTex = useMemo(
    () =>
      createBuildingSignTexture(
        titleLabel,
        building.shortDesc,
        building.accentHex,
        gl.capabilities.getMaxAnisotropy()
      ),
    [titleLabel, building.shortDesc, building.accentHex, gl]
  );

  useEffect(() => () => signTex.dispose(), [signTex]);

  useFrame(({ clock }) => {
    if (reducedMotion || !beaconRef.current) return;
    const t = clock.getElapsedTime();
    beaconRef.current.rotation.y = t * 0.9;
    beaconRef.current.position.y = 5.25 + Math.sin(t * 2 + building.x) * 0.14;
  });

  return (
    <group
      position={[building.x, 0, building.z]}
      rotation={[0, facingYaw, 0]}
      name={`building-${building.id}`}
    >
      {/* Front Entrance Proximity Trigger Pad */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.025, 3.6]}>
        <ringGeometry args={[1.15, 1.48, 32]} />
        <meshBasicMaterial
          color={highlighted ? building.accentHex : palette.accentPrimary}
          transparent
          opacity={highlighted ? 0.92 : 0.45}
          polygonOffset
          polygonOffsetFactor={-1}
          polygonOffsetUnits={-1}
        />
      </mesh>

      {/* Stepped Foundation Plinth */}
      <mesh position={[0, 0.22, 0]} receiveShadow castShadow>
        <cylinderGeometry args={[2.8, 3.1, 0.44, 8]} />
        <meshStandardMaterial color="#120f26" roughness={0.62} metalness={0.35} />
      </mesh>

      {/* Main Architectural Pavilion Hull */}
      <mesh
        position={[0, 1.65, 0]}
        castShadow
        receiveShadow
        onClick={(e) => {
          e.stopPropagation();
          onSelect();
        }}
        onPointerOver={(e) => {
          e.stopPropagation();
          setHovered(true);
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={() => {
          setHovered(false);
          document.body.style.cursor = 'auto';
        }}
      >
        <cylinderGeometry args={[2.1, 2.45, 2.5, 6]} />
        <meshStandardMaterial
          color="#171433"
          roughness={0.5}
          metalness={0.42}
          emissive={highlighted ? building.accentHex : '#000000'}
          emissiveIntensity={highlighted ? 0.18 : 0}
        />
      </mesh>

      {/* Roof Trim Collar */}
      <mesh position={[0, 2.95, 0]} castShadow>
        <cylinderGeometry args={[2.35, 2.15, 0.3, 6]} />
        <meshStandardMaterial
          color="#0f172a"
          emissive={building.accentHex}
          emissiveIntensity={highlighted ? 0.65 : 0.28}
          roughness={0.28}
          metalness={0.65}
        />
      </mesh>

      {/* Framed Entrance Doorway with Solid Side Jambs (+Z facing center) */}
      <group position={[0, 0.44, 2.18]}>
        <mesh position={[-0.78, 0.95, 0]} castShadow>
          <boxGeometry args={[0.32, 1.9, 0.42]} />
          <meshStandardMaterial color="#1e1b4b" roughness={0.45} metalness={0.5} />
        </mesh>
        <mesh position={[0.78, 0.95, 0]} castShadow>
          <boxGeometry args={[0.32, 1.9, 0.42]} />
          <meshStandardMaterial color="#1e1b4b" roughness={0.45} metalness={0.5} />
        </mesh>
        <mesh position={[0, 1.92, 0]} castShadow>
          <boxGeometry args={[1.88, 0.28, 0.48]} />
          <meshStandardMaterial color={building.accentHex} emissive={building.accentHex} emissiveIntensity={0.45} roughness={0.25} />
        </mesh>
        {/* Glowing Portal Threshold */}
        <mesh
          position={[0, 0.92, 0.04]}
          onClick={(e) => {
            e.stopPropagation();
            onSelect();
          }}
        >
          <planeGeometry args={[1.22, 1.75]} />
          <meshBasicMaterial color={building.accentHex} transparent opacity={highlighted ? 0.88 : 0.58} />
        </mesh>
      </group>

      {/* Unique Floating Landmark Crown Beacon */}
      <mesh ref={beaconRef} position={[0, 5.25, 0]} castShadow>
        {building.glyph === 'battle' && <coneGeometry args={[0.72, 1.4, 4]} />}
        {building.glyph === 'economy' && <boxGeometry args={[0.95, 0.95, 0.95]} />}
        {building.glyph === 'archive' && <icosahedronGeometry args={[0.68, 1]} />}
        {building.glyph === 'simulator' && <octahedronGeometry args={[0.72, 0]} />}
        {building.glyph === 'vault' && <dodecahedronGeometry args={[0.68, 0]} />}
        {building.glyph === 'plaza' && <sphereGeometry args={[0.65, 16, 16]} />}
        {building.glyph === 'avatar' && <torusKnotGeometry args={[0.45, 0.14, 48, 8]} />}
        <meshStandardMaterial
          color={building.accentHex}
          emissive={building.accentHex}
          emissiveIntensity={highlighted ? 0.95 : 0.55}
          roughness={0.18}
          metalness={0.6}
        />
      </mesh>

      {/* Crisp 3D Procedural Signboard Sprite (Zero React portal unmount errors) */}
      <sprite
        position={[0, 3.75, 0.4]}
        scale={[4.8, 1.35, 1]}
        onClick={(e) => {
          e.stopPropagation();
          onSelect();
        }}
      >
        <spriteMaterial map={signTex} transparent depthWrite={false} />
      </sprite>
    </group>
  );
}

export function PlazaBuildings3D({
  theme,
  activeBossesCount,
  reducedMotion,
  onEnterDestination,
}: PlazaBuildings3DProps) {
  const nearbyId = useWorldStore((s) => s.nearbyBuilding?.id ?? null);

  return (
    <group name="plaza-buildings">
      {PLAZA_BUILDINGS_3D.map((b) => (
        <BuildingLandmarkMesh
          key={b.id}
          building={b}
          theme={theme}
          activeBossesCount={activeBossesCount}
          isNear={nearbyId === b.id}
          reducedMotion={reducedMotion}
          onSelect={() => {
            soundEngine.playSfx('enter');
            onEnterDestination(b.id);
          }}
        />
      ))}
    </group>
  );
}
