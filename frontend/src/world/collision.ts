import type { DestinationId } from '../types/aurarupee';

export type BuildingDestinationId = Exclude<DestinationId, 'plaza' | 'settings'>;

export interface BuildingZone {
  id: BuildingDestinationId;
  name: string;
  shortDesc: string;
  x: number;
  z: number;
  solidRadius: number;
  interactRadius: number;
  accentHex: string;
  glyph: 'plaza' | 'battle' | 'economy' | 'archive' | 'simulator' | 'vault' | 'avatar';
}

export interface CircleObstacle {
  x: number;
  z: number;
  radius: number;
}

export const PLAZA_RADIUS = 34;
export const PLAYER_RADIUS = 0.65;
export const SPAWN_POSITION = { x: 0, z: 6.2 };

export const PLAZA_BUILDINGS_3D: BuildingZone[] = [
  {
    id: 'dashboard',
    name: 'Nexus Plaza',
    shortDesc: 'Financial overview & daily balance',
    x: 0,
    z: -20,
    solidRadius: 2.9,
    interactRadius: 5.8,
    accentHex: '#22d3ee',
    glyph: 'plaza',
  },
  {
    id: 'battle',
    name: 'Battle District',
    shortDesc: '4 bosses & sequential missions',
    x: 15.6,
    z: -12.5,
    solidRadius: 3.1,
    interactRadius: 6.0,
    accentHex: '#fb923c',
    glyph: 'battle',
  },
  {
    id: 'economy',
    name: 'Economy Terminal',
    shortDesc: 'Transactions, categories & budgets',
    x: 19.5,
    z: 4.5,
    solidRadius: 2.9,
    interactRadius: 5.8,
    accentHex: '#38bdf8',
    glyph: 'economy',
  },
  {
    id: 'archive',
    name: 'Mind Archive',
    shortDesc: 'Financial DNA & spending patterns',
    x: 8.7,
    z: 18.0,
    solidRadius: 2.8,
    interactRadius: 5.8,
    accentHex: '#a855f7',
    glyph: 'archive',
  },
  {
    id: 'simulator',
    name: 'Future Simulator',
    shortDesc: 'Decision Lab & 7-day watchlist',
    x: -8.7,
    z: 18.0,
    solidRadius: 2.8,
    interactRadius: 5.8,
    accentHex: '#60a5fa',
    glyph: 'simulator',
  },
  {
    id: 'vault',
    name: 'Achievement Vault',
    shortDesc: 'Flex Tokens, tiers & unlocks',
    x: -19.5,
    z: 4.5,
    solidRadius: 2.9,
    interactRadius: 5.8,
    accentHex: '#fbbf24',
    glyph: 'vault',
  },
  {
    id: 'avatar',
    name: 'Avatar Studio',
    shortDesc: 'Customise Explorer & Crystal Wisp',
    x: -15.6,
    z: -12.5,
    solidRadius: 2.8,
    interactRadius: 5.8,
    accentHex: '#e879f9',
    glyph: 'avatar',
  },
];

export const CENTRAL_CORE_OBSTACLE: CircleObstacle = {
  x: 0,
  z: 0,
  radius: 2.3,
};

export const PLAZA_OBSTACLES: CircleObstacle[] = [
  CENTRAL_CORE_OBSTACLE,
  ...PLAZA_BUILDINGS_3D.map((b) => ({
    x: b.x,
    z: b.z,
    radius: b.solidRadius,
  })),
];

export function resolvePlazaMovement(
  currentX: number,
  currentZ: number,
  dx: number,
  dz: number,
  obstacles: CircleObstacle[] = PLAZA_OBSTACLES,
  plazaRadius: number = PLAZA_RADIUS,
  playerRadius: number = PLAYER_RADIUS
): { x: number; z: number } {
  let x = currentX + dx;
  let z = currentZ + dz;

  // Slide cleanly out of any circular building/core footprint
  for (const obs of obstacles) {
    const minDist = obs.radius + playerRadius;
    const vx = x - obs.x;
    const vz = z - obs.z;
    const dist = Math.hypot(vx, vz);
    if (dist < minDist) {
      if (dist > 0.0001) {
        const push = minDist / dist;
        x = obs.x + vx * push;
        z = obs.z + vz * push;
      } else {
        x = obs.x;
        z = obs.z + minDist;
      }
    }
  }

  // Clamp smoothly within outer plaza perimeter ring
  const maxDist = Math.max(1, plazaRadius - playerRadius);
  const centerDist = Math.hypot(x, z);
  if (centerDist > maxDist) {
    const scale = maxDist / centerDist;
    x *= scale;
    z *= scale;
  }

  return { x, z };
}

export function findNearbyBuilding(
  playerX: number,
  playerZ: number,
  buildings: BuildingZone[] = PLAZA_BUILDINGS_3D
): BuildingZone | null {
  let closest: BuildingZone | null = null;
  let bestDist = Infinity;

  for (const b of buildings) {
    const d = Math.hypot(b.x - playerX, b.z - playerZ);
    if (d <= b.interactRadius && d < bestDist) {
      bestDist = d;
      closest = b;
    }
  }

  return closest;
}

export function getBuildingSpawnPad(
  dest: DestinationId | null
): { x: number; z: number; yaw: number } {
  if (!dest || dest === 'plaza' || dest === 'settings') {
    return { x: SPAWN_POSITION.x, z: SPAWN_POSITION.z, yaw: Math.PI };
  }
  const b = PLAZA_BUILDINGS_3D.find((item) => item.id === dest);
  if (!b) {
    return { x: SPAWN_POSITION.x, z: SPAWN_POSITION.z, yaw: Math.PI };
  }
  const len = Math.hypot(b.x, b.z) || 1;
  const dirX = -b.x / len;
  const dirZ = -b.z / len;
  const padDist = b.solidRadius + 2.2;
  return {
    x: b.x + dirX * padDist,
    z: b.z + dirZ * padDist,
    yaw: Math.atan2(dirX, dirZ),
  };
}

export function getCompanionTarget(
  playerX: number,
  playerZ: number,
  playerYaw: number,
  timeSec: number
): { x: number; y: number; z: number } {
  // Position companion clearly to the Explorer's right-rear shoulder
  const forwardX = Math.sin(playerYaw);
  const forwardZ = Math.cos(playerYaw);
  const rightX = Math.cos(playerYaw);
  const rightZ = -Math.sin(playerYaw);

  return {
    x: playerX - forwardX * 0.25 + rightX * 1.38,
    y: 1.82 + Math.sin(timeSec * 2.6) * 0.14,
    z: playerZ - forwardZ * 0.25 + rightZ * 1.38,
  };
}
