import { create } from 'zustand';
import type { AvatarPose, DestinationId } from '../types/aurarupee';
import type { BuildingZone } from '../world/collision';

export type CameraMode = 'follow' | 'cinematic';

interface WorldStoreState {
  nearbyBuilding: BuildingZone | null;
  cameraMode: CameraMode;
  playerPose: AvatarPose;
  lastRoomExited: DestinationId | null;
  webglFailed: boolean;
  prefer2DFallback: boolean;
  joyInput: { dx: number; dy: number };
  setNearbyBuilding: (building: BuildingZone | null) => void;
  setCameraMode: (mode: CameraMode) => void;
  setPlayerPose: (pose: AvatarPose) => void;
  setLastRoomExited: (dest: DestinationId | null) => void;
  setWebglFailed: (failed: boolean) => void;
  setPrefer2DFallback: (prefer2D: boolean) => void;
  setJoyInput: (dx: number, dy: number) => void;
}

export const useWorldStore = create<WorldStoreState>((set) => ({
  nearbyBuilding: null,
  cameraMode: 'follow',
  playerPose: 'idle',
  lastRoomExited: null,
  webglFailed: false,
  prefer2DFallback: false,
  joyInput: { dx: 0, dy: 0 },
  setNearbyBuilding: (nearbyBuilding) => set({ nearbyBuilding }),
  setCameraMode: (cameraMode) => set({ cameraMode }),
  setPlayerPose: (playerPose) => set({ playerPose }),
  setLastRoomExited: (lastRoomExited) => set({ lastRoomExited }),
  setWebglFailed: (webglFailed) => set({ webglFailed }),
  setPrefer2DFallback: (prefer2DFallback) => set({ prefer2DFallback }),
  setJoyInput: (dx, dy) => set({ joyInput: { dx, dy } }),
}));
