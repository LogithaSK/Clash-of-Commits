import { useId } from 'react';
import { motion } from 'motion/react';
import type { BossId } from '../../types/aurarupee';

export type BossAnimState = 'idle' | 'move' | 'attack' | 'damaged' | 'defeated';

interface BossSvgProps {
  bossId: BossId;
  animState?: BossAnimState;
  size?: number;
  reducedMotion?: boolean;
  className?: string;
}

export function BossSvg({
  bossId,
  animState = 'idle',
  size = 180,
  reducedMotion = false,
  className = '',
}: BossSvgProps) {
  const uid = useId().replace(/:/g, '');

  const anim = reducedMotion
    ? {}
    : animState === 'damaged'
      ? { x: [0, -12, 12, -7, 0], filter: ['brightness(1)', 'brightness(2)', 'brightness(1)'] }
      : animState === 'attack'
        ? { scale: [1, 1.14, 0.95, 1], x: [0, -18, 0] }
        : animState === 'defeated'
          ? { opacity: [1, 0.55], scale: [1, 0.92], y: [0, 8] }
          : animState === 'move'
            ? { y: [0, -7, 0], x: [0, 6, -6, 0] }
            : { y: [0, -6, 0] };

  const transition = reducedMotion
    ? undefined
    : animState === 'damaged'
      ? { duration: 0.45, ease: 'easeOut' as const }
      : animState === 'attack'
        ? { duration: 0.6, ease: 'easeInOut' as const }
        : animState === 'defeated'
          ? { duration: 0.5, fill: 'forwards' }
          : { duration: bossId === 'shopping-goblin' ? 1.35 : 2.5, repeat: Infinity, ease: 'easeInOut' as const };

  return (
    <div
      className={`relative inline-flex items-center justify-center select-none ${className}`}
      style={{ width: size, height: size }}
      aria-label={`${bossId} creature (${animState})`}
    >
      <motion.svg
        viewBox="0 0 190 190"
        className="w-full h-full overflow-visible"
        animate={anim}
        transition={transition}
      >
        <defs>
          <linearGradient id={`hunger-grad-${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#fb923c" />
            <stop offset="100%" stopColor="#9a3412" />
          </linearGradient>
          <linearGradient id={`goblin-grad-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#a3e635" />
            <stop offset="100%" stopColor="#3f6212" />
          </linearGradient>
          <linearGradient id={`impulse-grad-${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#22d3ee" />
            <stop offset="100%" stopColor="#1e3a8a" />
          </linearGradient>
          <linearGradient id={`patience-grad-${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#c084fc" />
            <stop offset="100%" stopColor="#3b0764" />
          </linearGradient>
        </defs>

        {bossId === 'hunger-monster' && (
          <g opacity={animState === 'defeated' ? 0.55 : 1}>
            {/* Giant Bulky Orange/Crimson Oni-Furnace Beast */}
            <ellipse cx="95" cy="175" rx="64" ry="11" fill="rgba(0,0,0,0.52)" />
            {/* Fiery Shoulder Spikes */}
            <polygon points="34,62 18,40 48,48" fill="#f97316" stroke="#431407" strokeWidth="2.2" />
            <polygon points="156,62 172,40 142,48" fill="#f97316" stroke="#431407" strokeWidth="2.2" />
            {/* Massive Torso */}
            <path
              d="M32 142 C20 96, 42 46, 95 44 C148 46, 170 96, 158 142 C142 166, 48 166, 32 142 Z"
              fill={`url(#hunger-grad-${uid})`}
              stroke="#431407"
              strokeWidth="3"
            />
            {/* Glowing Magma Furnace Belly + Plates */}
            <ellipse cx="95" cy="122" rx="38" ry="28" fill="#7c2d12" stroke="#fdba74" strokeWidth="2.2" />
            <path d="M72 126 Q95 92 118 126 Q95 142 72 126 Z" fill="#fbbf24" />
            <path d="M82 124 Q95 106 108 124 Z" fill="#fef08a" />
            {/* Heavy Clawed Gauntlets */}
            <path d="M34 90 C10 100, 10 134, 28 144 L46 128 Z" fill="#c2410c" stroke="#431407" strokeWidth="2.6" />
            <path d="M156 90 C180 100, 180 134, 162 144 L144 128 Z" fill="#c2410c" stroke="#431407" strokeWidth="2.6" />
            {/* Twin Oni Horns */}
            <path d="M54 55 C38 28, 45 10, 65 22 L69 48 Z" fill="#fef08a" stroke="#431407" strokeWidth="2.4" />
            <path d="M136 55 C152 28, 145 10, 125 22 L121 48 Z" fill="#fef08a" stroke="#431407" strokeWidth="2.4" />
            {/* Brow Ridge & Raging Amber Eyes */}
            <path d="M62 67 L84 75 L64 83 Z" fill="#fef08a" stroke="#431407" strokeWidth="1.8" />
            <path d="M128 67 L106 75 L126 83 Z" fill="#fef08a" stroke="#431407" strokeWidth="1.8" />
            <circle cx="71" cy="75" r="2.2" fill="#dc2626" />
            <circle cx="119" cy="75" r="2.2" fill="#dc2626" />
            {/* Toothy Jaw */}
            <path
              d="M66 96 Q95 110 124 96 L115 86 L105 95 L95 86 L85 95 L75 86 Z"
              fill="#ffffff"
              stroke="#431407"
              strokeWidth="1.8"
            />
          </g>
        )}

        {bossId === 'shopping-goblin' && (
          <g opacity={animState === 'defeated' ? 0.55 : 1}>
            {/* Small Mischievous Acid-Green Tech-Goblin */}
            <ellipse cx="95" cy="166" rx="38" ry="8" fill="rgba(0,0,0,0.48)" />
            {/* Overflowing Holographic Loot Bag */}
            <rect x="110" y="76" width="42" height="48" rx="12" fill="#14532d" stroke="#84cc16" strokeWidth="2.4" />
            <rect x="120" y="62" width="18" height="18" rx="4" fill="#bef264" stroke="#052e16" strokeWidth="1.8" />
            <polygon points="136,64 148,54 144,72" fill="#22d3ee" opacity="0.85" />
            {/* Pointed Ears with Piercing Ring */}
            <polygon points="56,78 22,62 48,94" fill={`url(#goblin-grad-${uid})`} stroke="#052e16" strokeWidth="2.4" />
            <polygon points="124,78 158,62 132,94" fill={`url(#goblin-grad-${uid})`} stroke="#052e16" strokeWidth="2.4" />
            <circle cx="33" cy="76" r="3.5" fill="none" stroke="#fbbf24" strokeWidth="1.8" />
            {/* Agile Tunic */}
            <path d="M66 106 L116 106 L124 152 L58 152 Z" fill="#0f172a" stroke="#a3e635" strokeWidth="2.2" />
            <path d="M74 108 L91 124 L108 108" fill="none" stroke="#bef264" strokeWidth="2.4" />
            {/* Goblin Head */}
            <circle cx="91" cy="84" r="30" fill={`url(#goblin-grad-${uid})`} stroke="#052e16" strokeWidth="2.6" />
            {/* Dual-Lens Scanner Goggles */}
            <circle cx="104" cy="80" r="12" fill="#ecfccb" fillOpacity="0.48" stroke="#d9f99d" strokeWidth="2.6" />
            <circle cx="77" cy="82" r="7" fill="#052e16" />
            <circle cx="78.8" cy="80" r="2.2" fill="#d9f99d" />
            <circle cx="104" cy="80" r="4" fill="#052e16" />
            <circle cx="105.5" cy="78.5" r="1.5" fill="#d9f99d" />
            {/* Mischievous Fang Smirk */}
            <path d="M74 97 Q92 108 108 93" fill="none" stroke="#052e16" strokeWidth="2.6" strokeLinecap="round" />
            <polygon points="82,98 85,104 88,99" fill="#ffffff" />
            <polygon points="99,96 102,102 104,95" fill="#ffffff" />
          </g>
        )}

        {bossId === 'impulse-phantom' && (
          <g opacity={animState === 'defeated' ? 0.55 : 1}>
            {/* Medium Agile Cyan/Blue Cyber-Wraith */}
            <ellipse cx="95" cy="172" rx="44" ry="8" fill="rgba(0,0,0,0.45)" />
            {/* Floating Crystalline Energy Blades */}
            <polygon points="18,90 48,64 42,108" fill="#22d3ee" stroke="#ecfeff" strokeWidth="1.2" opacity="0.9" />
            <polygon points="172,90 142,64 148,108" fill="#22d3ee" stroke="#ecfeff" strokeWidth="1.2" opacity="0.9" />
            {/* Crackling Arc Wisps */}
            <path d="M36 50 L50 42 L44 62" fill="none" stroke="#67e8f9" strokeWidth="2" />
            <path d="M154 50 L140 42 L146 62" fill="none" stroke="#67e8f9" strokeWidth="2" />
            {/* Spectral Cloak */}
            <path
              d="M54 56 C54 26, 136 26, 136 56 L148 138 L124 125 L108 150 L95 130 L80 152 L66 125 L42 138 Z"
              fill={`url(#impulse-grad-${uid})`}
              stroke="#67e8f9"
              strokeWidth="2.4"
            />
            {/* Jagged Cyber Mask */}
            <path d="M64 56 L95 45 L126 56 L118 82 L95 91 L72 82 Z" fill="#090d1a" stroke="#22d3ee" strokeWidth="2.2" />
            {/* Sharp Neon Visor Slits */}
            <polygon points="73,63 89,69 75,74" fill="#67e8f9" />
            <polygon points="117,63 101,69 115,74" fill="#67e8f9" />
            {/* Pulsing Core Crystal */}
            <polygon points="95,98 110,114 95,130 80,114" fill="#67e8f9" stroke="#ffffff" strokeWidth="1.2" />
          </g>
        )}

        {bossId === 'patience-phantom' && (
          <g opacity={animState === 'defeated' ? 0.55 : 1}>
            {/* Tall Slender Violet/Magenta Chronos Mystic */}
            <ellipse cx="95" cy="176" rx="36" ry="7" fill="rgba(0,0,0,0.48)" />
            {/* Concentric Arcane Clockwork Rings */}
            <circle cx="95" cy="58" r="50" fill="none" stroke="#e879f9" strokeWidth="2" strokeDasharray="7 5" opacity="0.85" />
            <circle cx="95" cy="58" r="38" fill="none" stroke="#fbbf24" strokeWidth="1.3" opacity="0.65" />
            <line x1="95" y1="58" x2="95" y2="20" stroke="#fdf4ff" strokeWidth="2.4" strokeLinecap="round" />
            <line x1="95" y1="58" x2="122" y2="69" stroke="#e879f9" strokeWidth="2.4" strokeLinecap="round" />
            {/* Tall Slender Astral Robe + Flowing Side Ribbons */}
            <path d="M68 78 C48 98, 44 126, 54 148" fill="none" stroke="#e879f9" strokeWidth="2.4" strokeLinecap="round" />
            <path d="M122 78 C142 98, 146 126, 136 148" fill="none" stroke="#e879f9" strokeWidth="2.4" strokeLinecap="round" />
            <path
              d="M72 48 C72 22, 118 22, 118 48 L126 160 L104 148 L95 166 L86 148 L64 160 Z"
              fill={`url(#patience-grad-${uid})`}
              stroke="#e879f9"
              strokeWidth="2.4"
            />
            {/* Enigmatic Half-Lidded Eyes */}
            <path d="M77 52 Q85 47 91 52 Q85 57 77 52 Z" fill="#fdf4ff" />
            <path d="M99 52 Q105 47 113 52 Q105 57 99 52 Z" fill="#fdf4ff" />
            <circle cx="84" cy="52" r="2" fill="#701a75" />
            <circle cx="106" cy="52" r="2" fill="#701a75" />
            {/* Glowing Hourglass Seal */}
            <polygon points="85,84 105,84 95,98 105,112 85,112 95,98" fill="#e879f9" stroke="#fdf4ff" strokeWidth="1.3" />
          </g>
        )}
      </motion.svg>
    </div>
  );
}
