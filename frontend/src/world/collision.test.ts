import test from 'node:test';
import assert from 'node:assert/strict';
import {
  PLAZA_BUILDINGS_3D,
  PLAZA_RADIUS,
  PLAYER_RADIUS,
  findNearbyBuilding,
  getBuildingSpawnPad,
  getCompanionTarget,
  resolvePlazaMovement,
} from './collision';

test('resolvePlazaMovement clamps within outer plaza perimeter', () => {
  const res = resolvePlazaMovement(0, 0, 100, 0);
  const dist = Math.hypot(res.x, res.z);
  assert.ok(dist <= PLAZA_RADIUS - PLAYER_RADIUS + 1e-6);
});

test('resolvePlazaMovement slides cleanly around central Aura spire and buildings', () => {
  // Start just south of central core (radius 2.3 + player 0.65 = 2.95) and push diagonally into it
  const res = resolvePlazaMovement(0.5, 3.2, -0.4, -1.2);
  const distFromCenter = Math.hypot(res.x, res.z);
  assert.ok(distFromCenter >= 2.3 + PLAYER_RADIUS - 1e-5);
  // Ensure sliding retained lateral x offset rather than snapping to center
  assert.ok(res.x > 0);
});

test('findNearbyBuilding detects closest building inside interact radius', () => {
  const economy = PLAZA_BUILDINGS_3D.find((b) => b.id === 'economy')!;
  const near = findNearbyBuilding(economy.x - 4.0, economy.z);
  assert.equal(near?.id, 'economy');

  const far = findNearbyBuilding(0, 6.2);
  assert.equal(far, null);
});

test('getBuildingSpawnPad places player outside solid footprint facing plaza center', () => {
  const battle = PLAZA_BUILDINGS_3D.find((b) => b.id === 'battle')!;
  const pad = getBuildingSpawnPad('battle');
  const distFromBuilding = Math.hypot(pad.x - battle.x, pad.z - battle.z);
  assert.ok(distFromBuilding > battle.solidRadius + PLAYER_RADIUS);
});

test('getCompanionTarget keeps Crystal Wisp offset above ground near player shoulder', () => {
  const pos = getCompanionTarget(4, -5, 0, 0);
  const horizDist = Math.hypot(pos.x - 4, pos.z + 5);
  assert.ok(horizDist > 1.0 && horizDist < 2.2);
  assert.ok(pos.y > 1.2 && pos.y < 2.0);
});
