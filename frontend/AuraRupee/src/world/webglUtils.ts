import * as THREE from 'three';
import type { ThemeId } from '../types/aurarupee';

export interface Theme3DPalette {
  skyHex: string;
  fogHex: string;
  groundHex: string;
  plazaHex: string;
  gridHex: string;
  accentPrimary: string;
  accentSecondary: string;
  keyLightHex: string;
  hemiSkyHex: string;
  hemiGroundHex: string;
}

export const THEME_3D_PALETTES: Record<ThemeId, Theme3DPalette> = {
  'neon-cyberpunk': {
    skyHex: '#04020d',
    fogHex: '#060312',
    groundHex: '#060412',
    plazaHex: '#0f0a22',
    gridHex: '#3b256e',
    accentPrimary: '#22d3ee',
    accentSecondary: '#e879f9',
    keyLightHex: '#fef3c7',
    hemiSkyHex: '#7dd3fc',
    hemiGroundHex: '#180c2e',
  },
  'fantasy-tech': {
    skyHex: '#07051a',
    fogHex: '#0d0a29',
    groundHex: '#090720',
    plazaHex: '#15103b',
    gridHex: '#4b4591',
    accentPrimary: '#fbbf24',
    accentSecondary: '#a78bfa',
    keyLightHex: '#fde68a',
    hemiSkyHex: '#c4b5fd',
    hemiGroundHex: '#181442',
  },
  'underground-city': {
    skyHex: '#04080a',
    fogHex: '#060f12',
    groundHex: '#060c0f',
    plazaHex: '#0d1b20',
    gridHex: '#1e4e52',
    accentPrimary: '#2dd4bf',
    accentSecondary: '#fb923c',
    keyLightHex: '#ffedd5',
    hemiSkyHex: '#5eead4',
    hemiGroundHex: '#081317',
  },
};

export interface WebGLProbeResult {
  supported: boolean;
  isSoftwareGl: boolean;
}

export function probeWebGLCapabilities(): WebGLProbeResult {
  if (typeof document === 'undefined') {
    return { supported: false, isSoftwareGl: true };
  }
  try {
    const canvas = document.createElement('canvas');
    const gl =
      (canvas.getContext('webgl2') as WebGL2RenderingContext | null) ||
      (canvas.getContext('webgl') as WebGLRenderingContext | null);
    if (!gl) {
      return { supported: false, isSoftwareGl: true };
    }
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const param = ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER;
    const gpu = String(gl.getParameter(param) ?? '');
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    const isSoftwareGl = /SwiftShader|llvmpipe|softpipe|Software|Basic Render/i.test(gpu);
    return { supported: true, isSoftwareGl };
  } catch {
    return { supported: false, isSoftwareGl: true };
  }
}

export function createPlazaFloorTexture(
  plazaHex: string,
  gridHex: string,
  accentHex: string,
  maxAnisotropy: number
): THREE.CanvasTexture {
  const size = 512;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    ctx.fillStyle = plazaHex;
    ctx.fillRect(0, 0, size, size);

    // Subtle tile bevel
    ctx.strokeStyle = gridHex;
    ctx.lineWidth = 2;
    for (let i = 0; i <= size; i += 64) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, size);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(size, i);
      ctx.stroke();
    }

    // Subtle glowing circuit intersections
    ctx.fillStyle = accentHex;
    ctx.globalAlpha = 0.25;
    for (let x = 64; x < size; x += 128) {
      for (let y = 64; y < size; y += 128) {
        ctx.fillRect(x - 3, y - 3, 6, 6);
      }
    }
    ctx.globalAlpha = 1;
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(16, 16);
  tex.anisotropy = Math.min(8, Math.max(1, maxAnisotropy));
  tex.needsUpdate = true;
  return tex;
}

export function createContactShadowTexture(): THREE.CanvasTexture {
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const grad = ctx.createRadialGradient(size / 2, size / 2, 4, size / 2, size / 2, size / 2);
    grad.addColorStop(0, 'rgba(0, 0, 0, 0.58)');
    grad.addColorStop(0.55, 'rgba(0, 0, 0, 0.25)');
    grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function createBuildingSignTexture(
  title: string,
  subtitle: string,
  accentHex: string,
  maxAnisotropy: number
): THREE.CanvasTexture {
  const width = 512;
  const height = 144;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    ctx.clearRect(0, 0, width, height);

    // Rounded dark card
    const r = 20;
    ctx.fillStyle = 'rgba(10, 8, 24, 0.92)';
    ctx.beginPath();
    ctx.roundRect(6, 6, width - 12, height - 12, r);
    ctx.fill();

    ctx.strokeStyle = accentHex;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.roundRect(6, 6, width - 12, height - 12, r);
    ctx.stroke();

    ctx.textAlign = 'center';
    ctx.fillStyle = '#f8fafc';
    ctx.font = '700 32px Outfit, Inter, system-ui, sans-serif';
    ctx.fillText(title, width / 2, 62);

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '500 20px "Plus Jakarta Sans", Inter, system-ui, sans-serif';
    ctx.fillText(subtitle, width / 2, 102);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = Math.min(8, Math.max(1, maxAnisotropy));
  tex.needsUpdate = true;
  return tex;
}
