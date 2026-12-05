import { useEffect, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import type { AvatarConfig, AvatarPose, CompanionConfig, DestinationId } from '../types/aurarupee';
import {
  PLAZA_OBSTACLES,
  PLAZA_RADIUS,
  findNearbyBuilding,
  getBuildingSpawnPad,
  resolvePlazaMovement,
} from './collision';
import { useWorldStore } from '../store/worldStore';
import { Explorer3D } from '../characters/Explorer3D';
import { Companion3D } from '../characters/Companion3D';
import { soundEngine } from '../audio/soundEngine';

interface ThirdPersonPlayerRigProps {
  avatar: AvatarConfig;
  companion: CompanionConfig;
  reducedMotion: boolean;
  isSoftwareGl: boolean;
  onEnterDestination: (dest: DestinationId) => void;
}

// Reusable scratch vectors (zero per-frame GC allocations)
const _camDesiredPos = new THREE.Vector3();
const _camLookTarget = new THREE.Vector3();

export function SoftwareGlPacer({
  isSoftwareGl,
  reducedMotion,
}: {
  isSoftwareGl: boolean;
  reducedMotion: boolean;
}) {
  const { gl, invalidate } = useThree();

  useEffect(() => {
    if (!isSoftwareGl) return;
    let alive = true;
    let timerId = 0;

    const scheduleNext = () => {
      if (!alive) return;
      if (document.hidden || reducedMotion) {
        timerId = window.setTimeout(scheduleNext, 250);
        return;
      }

      const rawGl = gl.getContext() as WebGL2RenderingContext | null;
      if (rawGl && typeof rawGl.fenceSync === 'function') {
        const sync = rawGl.fenceSync(rawGl.SYNC_GPU_COMMANDS_COMPLETE, 0);
        rawGl.flush();
        const poll = () => {
          if (!alive) {
            if (sync) rawGl.deleteSync(sync);
            return;
          }
          const status = sync ? rawGl.getSyncParameter(sync, rawGl.SYNC_STATUS) : rawGl.SIGNALED;
          if (status === rawGl.UNSIGNALED) {
            timerId = window.setTimeout(poll, 5);
          } else {
            if (sync) rawGl.deleteSync(sync);
            timerId = window.setTimeout(() => {
              if (!alive) return;
              invalidate();
              scheduleNext();
            }, 80);
          }
        };
        timerId = window.setTimeout(poll, 5);
      } else {
        timerId = window.setTimeout(() => {
          if (!alive) return;
          invalidate();
          scheduleNext();
        }, 90);
      }
    };

    invalidate();
    scheduleNext();

    return () => {
      alive = false;
      window.clearTimeout(timerId);
    };
  }, [gl, invalidate, isSoftwareGl, reducedMotion]);

  return null;
}

export function ThirdPersonPlayerRig({
  avatar,
  companion,
  reducedMotion,
  isSoftwareGl,
  onEnterDestination,
}: ThirdPersonPlayerRigProps) {
  const { camera, gl } = useThree();

  const lastRoomExited = useWorldStore((s) => s.lastRoomExited);
  const initialSpawn = getBuildingSpawnPad(lastRoomExited);

  const playerGroupRef = useRef<THREE.Group | null>(null);
  const keysRef = useRef<Set<string>>(new Set());
  const stepTimerRef = useRef(0);
  const lastPoseRef = useRef<AvatarPose>('idle');
  const lastNearIdRef = useRef<string | null>(null);

  // Camera spherical orbit state (yaw = 0 looks toward -Z from +Z)
  const camOrbitRef = useRef({
    yaw: 0,
    pitch: 0.44,
    distance: 11.5,
    dragging: false,
    lastX: 0,
    lastY: 0,
  });

  const enterRef = useRef(onEnterDestination);
  enterRef.current = onEnterDestination;

  const pose = useWorldStore((s) => s.playerPose);

  // Place player cleanly at entrance pad or center spawn when mounted
  useEffect(() => {
    const spawn = getBuildingSpawnPad(useWorldStore.getState().lastRoomExited);
    if (playerGroupRef.current) {
      playerGroupRef.current.position.set(spawn.x, 0, spawn.z);
      playerGroupRef.current.rotation.y = spawn.yaw;
    }
    const nearby = findNearbyBuilding(spawn.x, spawn.z);
    lastNearIdRef.current = nearby?.id ?? null;
    useWorldStore.getState().setNearbyBuilding(nearby);
  }, []);

  // Keyboard movement + [E] interact
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = document.activeElement?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      const key = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift'].includes(key)) {
        keysRef.current.add(key);
      }
      if (key === 'e') {
        const nearby = useWorldStore.getState().nearbyBuilding;
        if (nearby) {
          e.preventDefault();
          soundEngine.playSfx('enter');
          enterRef.current(nearby.id);
        }
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      keysRef.current.delete(e.key.toLowerCase());
    };

    const clearKeys = () => {
      keysRef.current.clear();
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    window.addEventListener('blur', clearKeys);
    document.addEventListener('visibilitychange', clearKeys);

    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('blur', clearKeys);
      document.removeEventListener('visibilitychange', clearKeys);
    };
  }, []);

  // Mouse drag orbit + scroll zoom bound strictly to the WebGL canvas element
  useEffect(() => {
    const dom = gl.domElement;

    const onPointerDown = (e: PointerEvent) => {
      if (e.button !== 0 && e.button !== 2) return;
      camOrbitRef.current.dragging = true;
      camOrbitRef.current.lastX = e.clientX;
      camOrbitRef.current.lastY = e.clientY;
    };

    const onPointerMove = (e: PointerEvent) => {
      if (!camOrbitRef.current.dragging) return;
      const dx = e.clientX - camOrbitRef.current.lastX;
      const dy = e.clientY - camOrbitRef.current.lastY;
      camOrbitRef.current.lastX = e.clientX;
      camOrbitRef.current.lastY = e.clientY;

      camOrbitRef.current.yaw -= dx * 0.0065;
      camOrbitRef.current.pitch = THREE.MathUtils.clamp(
        camOrbitRef.current.pitch + dy * 0.005,
        0.18,
        1.05
      );
    };

    const onPointerUp = () => {
      camOrbitRef.current.dragging = false;
    };

    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      camOrbitRef.current.distance = THREE.MathUtils.clamp(
        camOrbitRef.current.distance + e.deltaY * 0.008,
        6.5,
        18.5
      );
    };

    dom.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    dom.addEventListener('wheel', onWheel, { passive: false });

    return () => {
      dom.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      dom.removeEventListener('wheel', onWheel);
    };
  }, [gl]);

  useFrame((_, rawDelta) => {
    const dt = Math.min(rawDelta || (isSoftwareGl ? 0.08 : 0.016), 0.1);
    const player = playerGroupRef.current;
    if (!player) return;

    const keys = keysRef.current;
    const joy = useWorldStore.getState().joyInput;

    let inputForward = 0;
    let inputRight = 0;
    if (keys.has('w') || keys.has('arrowup')) inputForward += 1;
    if (keys.has('s') || keys.has('arrowdown')) inputForward -= 1;
    if (keys.has('a') || keys.has('arrowleft')) inputRight -= 1;
    if (keys.has('d') || keys.has('arrowright')) inputRight += 1;

    if (Math.abs(joy.dx) > 0.08 || Math.abs(joy.dy) > 0.08) {
      inputRight += joy.dx;
      inputForward -= joy.dy;
    }

    const inputMag = Math.hypot(inputForward, inputRight);
    let nextPose: AvatarPose = 'idle';

    if (inputMag > 0.05) {
      const fNorm = inputForward / inputMag;
      const rNorm = inputRight / inputMag;
      const running = keys.has('shift');
      const speed = running ? 11.2 : 7.6;

      // Move relative to current camera yaw
      const yaw = camOrbitRef.current.yaw;
      const forwardX = -Math.sin(yaw);
      const forwardZ = -Math.cos(yaw);
      const rightX = Math.cos(yaw);
      const rightZ = -Math.sin(yaw);

      const moveX = (forwardX * fNorm + rightX * rNorm) * speed * dt;
      const moveZ = (forwardZ * fNorm + rightZ * rNorm) * speed * dt;

      const resolved = resolvePlazaMovement(
        player.position.x,
        player.position.z,
        moveX,
        moveZ
      );
      player.position.x = resolved.x;
      player.position.z = resolved.z;

      // Smoothly turn character toward velocity heading
      const targetYaw = Math.atan2(moveX, moveZ);
      let angleDiff = targetYaw - player.rotation.y;
      while (angleDiff > Math.PI) angleDiff -= Math.PI * 2;
      while (angleDiff < -Math.PI) angleDiff += Math.PI * 2;
      player.rotation.y += angleDiff * Math.min(1, dt * 12);

      nextPose = running ? 'running' : 'walking';

      stepTimerRef.current += dt;
      if (stepTimerRef.current > 0.34) {
        stepTimerRef.current = 0;
        soundEngine.playSfx('step');
      }
    }

    if (nextPose !== lastPoseRef.current) {
      lastPoseRef.current = nextPose;
      useWorldStore.getState().setPlayerPose(nextPose);
    }

    // Update proximity building only when crossing trigger zone threshold
    const near = findNearbyBuilding(player.position.x, player.position.z);
    const nearId = near?.id ?? null;
    if (nearId !== lastNearIdRef.current) {
      lastNearIdRef.current = nearId;
      useWorldStore.getState().setNearbyBuilding(near);
    }

    // Third-person spring-damped chase camera with anti-clipping pull-in
    const orbit = camOrbitRef.current;
    let camDist = orbit.distance;
    const horizDist = Math.cos(orbit.pitch) * camDist;
    const vertOffset = Math.sin(orbit.pitch) * camDist + 1.6;

    const dirX = Math.sin(orbit.yaw);
    const dirZ = Math.cos(orbit.yaw);

    // Simple obstacle occlusion check: pull camera closer if inside a building radius
    for (const obs of PLAZA_OBSTACLES) {
      const testX = player.position.x + dirX * horizDist;
      const testZ = player.position.z + dirZ * horizDist;
      if (Math.hypot(testX - obs.x, testZ - obs.z) < obs.radius + 1.1) {
        camDist = Math.max(5.5, camDist * 0.68);
        break;
      }
    }

    const effHoriz = Math.cos(orbit.pitch) * camDist;
    const desiredX = player.position.x + dirX * effHoriz;
    const desiredZ = player.position.z + dirZ * effHoriz;
    const desiredY = Math.max(1.2, vertOffset);

    // Clamp camera subtly inside horizon ring
    const maxCamR = PLAZA_RADIUS + 14;
    const r = Math.hypot(desiredX, desiredZ);
    const clampScale = r > maxCamR ? maxCamR / r : 1;

    _camDesiredPos.set(desiredX * clampScale, desiredY, desiredZ * clampScale);
    _camLookTarget.set(player.position.x, 1.35, player.position.z);

    if (reducedMotion) {
      camera.position.copy(_camDesiredPos);
    } else {
      camera.position.x = THREE.MathUtils.damp(camera.position.x, _camDesiredPos.x, 8, dt);
      camera.position.y = THREE.MathUtils.damp(camera.position.y, _camDesiredPos.y, 8, dt);
      camera.position.z = THREE.MathUtils.damp(camera.position.z, _camDesiredPos.z, 8, dt);
    }
    camera.lookAt(_camLookTarget);
  });

  return (
    <>
      <group
        ref={playerGroupRef}
        position={[initialSpawn.x, 0, initialSpawn.z]}
        rotation={[0, initialSpawn.yaw, 0]}
      >
        <Explorer3D config={avatar} pose={pose} reducedMotion={reducedMotion} />
      </group>
      <Companion3D
        config={companion}
        playerGroupRef={playerGroupRef}
        initialSpawn={initialSpawn}
        reducedMotion={reducedMotion}
      />
    </>
  );
}
