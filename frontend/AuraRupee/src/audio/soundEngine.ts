import type { AudioSettings, ThemeId } from '../types/aurarupee';

export type SoundEffectKind =
  | 'click'
  | 'step'
  | 'enter'
  | 'exit'
  | 'portal'
  | 'theme-shift'
  | 'encounter'
  | 'aura-charge'
  | 'boss-hit'
  | 'reward'
  | 'pacified';

interface ThemeMusicSpec {
  chords: number[][];
  arpPattern: number[];
  bassRoots: number[];
  tempoMs: number;
  leadWave: OscillatorType;
  bassWave: OscillatorType;
  padFilterHz: number;
}

const THEME_MUSIC: Record<ThemeId, ThemeMusicSpec> = {
  'neon-cyberpunk': {
    // Cm9 -> Abmaj7 -> Fm9 -> G7sus4
    chords: [
      [261.63, 311.13, 392.0, 466.16],
      [207.65, 261.63, 311.13, 392.0],
      [174.61, 207.65, 261.63, 349.23],
      [196.0, 261.63, 293.66, 392.0],
    ],
    arpPattern: [0, 1, 2, 3, 2, 1, 3, 2],
    bassRoots: [65.41, 51.91, 43.65, 49.0],
    tempoMs: 240,
    leadWave: 'sawtooth',
    bassWave: 'sawtooth',
    padFilterHz: 950,
  },
  'fantasy-tech': {
    // Dmaj9 -> Bm7 -> Gmaj7 -> A6
    chords: [
      [293.66, 369.99, 440.0, 554.37],
      [246.94, 293.66, 369.99, 440.0],
      [196.0, 246.94, 293.66, 369.99],
      [220.0, 277.18, 329.63, 369.99],
    ],
    arpPattern: [0, 2, 1, 3, 2, 3, 1, 0],
    bassRoots: [73.42, 61.74, 49.0, 55.0],
    tempoMs: 280,
    leadWave: 'triangle',
    bassWave: 'sine',
    padFilterHz: 1450,
  },
  'underground-city': {
    // Dm -> Bb -> Gm -> A7
    chords: [
      [146.83, 220.0, 261.63, 349.23],
      [116.54, 174.61, 233.08, 293.66],
      [196.0, 233.08, 293.66, 349.23],
      [110.0, 164.81, 220.0, 277.18],
    ],
    arpPattern: [0, 0, 2, 1, 3, 1, 2, 0],
    bassRoots: [73.42, 58.27, 49.0, 55.0],
    tempoMs: 230,
    leadWave: 'square',
    bassWave: 'triangle',
    padFilterHz: 620,
  },
};

class AuraSoundEngine {
  private ctx: AudioContext | null = null;
  private musicGain: GainNode | null = null;
  private ambientGain: GainNode | null = null;
  private sfxGain: GainNode | null = null;
  private masterGain: GainNode | null = null;
  private initialized = false;
  private loopTimer: number | null = null;
  private ambientSource: AudioBufferSourceNode | null = null;
  private ambientFilter: BiquadFilterNode | null = null;
  private ambientOsc: OscillatorNode | null = null;
  private currentTheme: ThemeId = 'neon-cyberpunk';
  private battleIntensity = false;
  private settings: AudioSettings = {
    musicVolume: 0.45,
    ambientVolume: 0.35,
    sfxVolume: 0.65,
    muted: false,
  };
  private stepIndex = 0;

  public unlockAndStart(theme: ThemeId, settings: AudioSettings): void {
    this.currentTheme = theme;
    this.settings = settings;
    if (typeof window === 'undefined') return;

    if (!this.ctx) {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return;
      this.ctx = new AudioCtx();
      this.masterGain = this.ctx.createGain();
      this.musicGain = this.ctx.createGain();
      this.ambientGain = this.ctx.createGain();
      this.sfxGain = this.ctx.createGain();

      this.musicGain.connect(this.masterGain);
      this.ambientGain.connect(this.masterGain);
      this.sfxGain.connect(this.masterGain);
      this.masterGain.connect(this.ctx.destination);
    }

    if (this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }

    this.applySettings(settings);

    if (!this.initialized) {
      this.initialized = true;
      this.startAmbientLayer();
      this.startMusicSequencer();
    }
  }

  public updateSettings(settings: AudioSettings): void {
    this.settings = settings;
    this.applySettings(settings);
  }

  public setTheme(theme: ThemeId): void {
    if (this.currentTheme === theme) return;
    this.currentTheme = theme;
    if (this.initialized) {
      this.restartAmbientLayer();
      this.restartMusicSequencer();
    }
  }

  public setBattleMode(active: boolean): void {
    if (this.battleIntensity === active) return;
    this.battleIntensity = active;
    if (this.initialized) {
      this.restartMusicSequencer();
    }
  }

  private applySettings(settings: AudioSettings): void {
    if (!this.ctx || !this.masterGain || !this.musicGain || !this.ambientGain || !this.sfxGain) {
      return;
    }
    const now = this.ctx.currentTime;
    this.masterGain.gain.setTargetAtTime(settings.muted ? 0 : 1, now, 0.05);
    this.musicGain.gain.setTargetAtTime(settings.musicVolume * 0.16, now, 0.08);
    this.ambientGain.gain.setTargetAtTime(settings.ambientVolume * 0.1, now, 0.12);
    this.sfxGain.gain.setTargetAtTime(settings.sfxVolume * 0.28, now, 0.04);
  }

  private startAmbientLayer(): void {
    if (!this.ctx || !this.ambientGain) return;

    // 1. Sub-harmonic tone layer
    const osc = this.ctx.createOscillator();
    const oscFilter = this.ctx.createBiquadFilter();
    oscFilter.type = 'lowpass';

    // 2. Filtered pink-noise wind / city air / reactor texture
    const bufferSize = this.ctx.sampleRate * 2;
    const noiseBuffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = noiseBuffer.getChannelData(0);
    let b0 = 0;
    let b1 = 0;
    let b2 = 0;
    for (let i = 0; i < bufferSize; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.997 * b0 + white * 0.029;
      b1 = 0.985 * b1 + white * 0.032;
      b2 = 0.95 * b2 + white * 0.048;
      data[i] = (b0 + b1 + b2 + white * 0.06) * 0.28;
    }

    const noise = this.ctx.createBufferSource();
    noise.buffer = noiseBuffer;
    noise.loop = true;

    const noiseFilter = this.ctx.createBiquadFilter();
    noiseFilter.type = 'bandpass';
    noiseFilter.Q.value = 1.4;

    const noiseGain = this.ctx.createGain();
    noiseGain.gain.value = 0.35;

    if (this.currentTheme === 'neon-cyberpunk') {
      osc.type = 'sawtooth';
      osc.frequency.value = 65.41;
      oscFilter.frequency.value = 175;
      noiseFilter.frequency.value = 480;
    } else if (this.currentTheme === 'fantasy-tech') {
      osc.type = 'sine';
      osc.frequency.value = 146.83;
      oscFilter.frequency.value = 380;
      noiseFilter.frequency.value = 820;
    } else {
      osc.type = 'triangle';
      osc.frequency.value = 55.0;
      oscFilter.frequency.value = 140;
      noiseFilter.frequency.value = 240;
    }

    osc.connect(oscFilter);
    oscFilter.connect(this.ambientGain);
    osc.start();

    noise.connect(noiseFilter);
    noiseFilter.connect(noiseGain);
    noiseGain.connect(this.ambientGain);
    noise.start();

    this.ambientOsc = osc;
    this.ambientSource = noise;
    this.ambientFilter = noiseFilter;
  }

  private restartAmbientLayer(): void {
    try {
      this.ambientOsc?.stop();
      this.ambientOsc?.disconnect();
    } catch {
      // ignore
    }
    try {
      this.ambientSource?.stop();
      this.ambientSource?.disconnect();
    } catch {
      // ignore
    }
    this.ambientOsc = null;
    this.ambientSource = null;
    this.ambientFilter = null;
    this.startAmbientLayer();
  }

  private restartMusicSequencer(): void {
    if (this.loopTimer !== null && typeof window !== 'undefined') {
      window.clearInterval(this.loopTimer);
      this.loopTimer = null;
    }
    this.startMusicSequencer();
  }

  private startMusicSequencer(): void {
    if (this.loopTimer !== null || typeof window === 'undefined') return;
    const spec = THEME_MUSIC[this.currentTheme];
    const stepMs = this.battleIntensity ? Math.round(spec.tempoMs * 0.78) : spec.tempoMs;

    this.loopTimer = window.setInterval(() => {
      if (!this.ctx || !this.musicGain || this.settings.muted || this.settings.musicVolume <= 0.01) {
        return;
      }
      if (this.ctx.state !== 'running') return;

      const barIndex = Math.floor(this.stepIndex / 8) % spec.chords.length;
      const beatInBar = this.stepIndex % 8;
      const chord = spec.chords[barIndex];
      const now = this.ctx.currentTime;

      // 1. Warm Chord Pad on beat 0 of every bar
      if (beatInBar === 0) {
        chord.slice(0, 3).forEach((freq) => {
          if (!this.ctx || !this.musicGain) return;
          const padOsc = this.ctx.createOscillator();
          const padFilter = this.ctx.createBiquadFilter();
          const padEnv = this.ctx.createGain();
          padOsc.type = this.currentTheme === 'fantasy-tech' ? 'sine' : 'triangle';
          padOsc.frequency.setValueAtTime(freq * 0.5, now);
          padFilter.type = 'lowpass';
          padFilter.frequency.setValueAtTime(spec.padFilterHz, now);

          padEnv.gain.setValueAtTime(0.001, now);
          padEnv.gain.linearRampToValueAtTime(0.14, now + 0.28);
          padEnv.gain.exponentialRampToValueAtTime(0.001, now + (stepMs * 7.6) / 1000);

          padOsc.connect(padFilter);
          padFilter.connect(padEnv);
          padEnv.connect(this.musicGain);
          padOsc.start(now);
          padOsc.stop(now + (stepMs * 7.8) / 1000);
        });
      }

      // 2. Driving Bass Pulse on even beats (every beat in Battle Mode)
      if (beatInBar % 2 === 0 || this.battleIntensity) {
        const bassFreq = spec.bassRoots[barIndex] * (beatInBar === 4 && this.battleIntensity ? 1.5 : 1);
        const bassOsc = this.ctx.createOscillator();
        const bassFilter = this.ctx.createBiquadFilter();
        const bassEnv = this.ctx.createGain();

        bassOsc.type = spec.bassWave;
        bassOsc.frequency.setValueAtTime(bassFreq, now);
        bassFilter.type = 'lowpass';
        bassFilter.frequency.setValueAtTime(this.battleIntensity ? 380 : 240, now);

        bassEnv.gain.setValueAtTime(0.001, now);
        bassEnv.gain.linearRampToValueAtTime(this.battleIntensity ? 0.36 : 0.25, now + 0.02);
        bassEnv.gain.exponentialRampToValueAtTime(0.001, now + stepMs / 1000);

        bassOsc.connect(bassFilter);
        bassFilter.connect(bassEnv);
        bassEnv.connect(this.musicGain);
        bassOsc.start(now);
        bassOsc.stop(now + stepMs / 1000 + 0.02);
      }

      // 3. Melodic Arpeggio Lead
      const noteIdx = spec.arpPattern[beatInBar];
      const leadFreq = chord[noteIdx] * (beatInBar === 7 ? 2 : 1);
      const leadOsc = this.ctx.createOscillator();
      const leadFilter = this.ctx.createBiquadFilter();
      const leadEnv = this.ctx.createGain();

      leadOsc.type = spec.leadWave;
      leadOsc.frequency.setValueAtTime(leadFreq, now);
      leadFilter.type = 'lowpass';
      leadFilter.frequency.setValueAtTime(this.battleIntensity ? 2200 : spec.padFilterHz * 1.4, now);

      leadEnv.gain.setValueAtTime(0.001, now);
      leadEnv.gain.linearRampToValueAtTime(0.18, now + 0.025);
      leadEnv.gain.exponentialRampToValueAtTime(0.001, now + (stepMs * 0.95) / 1000);

      leadOsc.connect(leadFilter);
      leadFilter.connect(leadEnv);
      leadEnv.connect(this.musicGain);
      leadOsc.start(now);
      leadOsc.stop(now + stepMs / 1000 + 0.02);

      this.stepIndex += 1;
    }, stepMs);
  }

  public playSfx(kind: SoundEffectKind): void {
    if (!this.ctx || !this.sfxGain || this.settings.muted || this.settings.sfxVolume <= 0.01) {
      return;
    }
    if (this.ctx.state !== 'running') return;

    const now = this.ctx.currentTime;

    const tone = (
      type: OscillatorType,
      startFreq: number,
      endFreq: number,
      duration: number,
      gainPeak: number,
      delay = 0
    ) => {
      if (!this.ctx || !this.sfxGain) return;
      const o = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      const t = now + delay;
      o.type = type;
      o.frequency.setValueAtTime(startFreq, t);
      o.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), t + duration);
      g.gain.setValueAtTime(0.001, t);
      g.gain.linearRampToValueAtTime(gainPeak, t + 0.015);
      g.gain.exponentialRampToValueAtTime(0.001, t + duration);
      o.connect(g);
      g.connect(this.sfxGain);
      o.start(t);
      o.stop(t + duration + 0.02);
    };

    switch (kind) {
      case 'click':
        tone('sine', 540, 760, 0.07, 0.25);
        break;
      case 'step':
        tone('triangle', 145 + Math.random() * 20, 72, 0.055, 0.14);
        break;
      case 'enter':
        tone('triangle', 320, 640, 0.16, 0.3);
        tone('sine', 640, 960, 0.22, 0.2, 0.06);
        break;
      case 'exit':
        tone('triangle', 560, 260, 0.16, 0.26);
        break;
      case 'portal':
        tone('sine', 220, 880, 0.36, 0.32);
        tone('triangle', 330, 1320, 0.42, 0.2, 0.05);
        break;
      case 'theme-shift':
        [392, 523.25, 659.25].forEach((f, idx) => {
          tone('sine', f, f * 1.12, 0.28, 0.2, idx * 0.05);
        });
        break;
      case 'encounter':
        tone('sawtooth', 130, 65, 0.32, 0.34);
        tone('triangle', 260, 520, 0.36, 0.24, 0.08);
        break;
      case 'aura-charge':
        tone('sine', 300, 980, 0.36, 0.36);
        tone('triangle', 600, 1420, 0.38, 0.2, 0.06);
        break;
      case 'boss-hit':
        tone('sawtooth', 240, 48, 0.25, 0.48);
        tone('square', 440, 120, 0.14, 0.22);
        break;
      case 'reward':
        [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
          tone('sine', f, f, 0.24, 0.28, i * 0.065);
        });
        break;
      case 'pacified':
        [392.0, 523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
          tone('triangle', f, f * 1.02, 0.38, 0.3, i * 0.08);
        });
        break;
    }
  }

  public dispose(): void {
    if (this.loopTimer !== null && typeof window !== 'undefined') {
      window.clearInterval(this.loopTimer);
      this.loopTimer = null;
    }
    try {
      this.ambientOsc?.stop();
      this.ambientOsc?.disconnect();
    } catch {
      // ignore
    }
    try {
      this.ambientSource?.stop();
      this.ambientSource?.disconnect();
    } catch {
      // ignore
    }
    this.ambientOsc = null;
    this.ambientSource = null;
  }
}

export const soundEngine = new AuraSoundEngine();
