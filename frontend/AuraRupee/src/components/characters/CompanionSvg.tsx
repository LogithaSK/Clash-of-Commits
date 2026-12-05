import { useId } from 'react';
import { motion } from 'motion/react';
import type { CompanionConfig, CompanionMood } from '../../types/aurarupee';

interface CompanionSvgProps {
  config: CompanionConfig;
  mood?: CompanionMood;
  size?: number;
  reducedMotion?: boolean;
  className?: string;
}

export function CompanionSvg({
  config,
  mood = 'idle',
  size = 84,
  reducedMotion = false,
  className = '',
}: CompanionSvgProps) {
  const uid = useId().replace(/:/g, '');

  const floatAnim = reducedMotion
    ? {}
    : mood === 'attacking'
      ? { y: [0, -12, 3, -7], scale: [1, 1.18, 0.94, 1.06] }
      : mood === 'channeling'
        ? { y: [0, -7, 0], scale: [1, 1.1, 1] }
        : mood === 'happy'
          ? { y: [0, -12, 0], rotate: [0, 8, -8, 0] }
          : mood === 'moving'
            ? { y: [0, -6, 0], rotate: [0, 5, 0] }
            : { y: [0, -8, 0] };

  const floatTransition = reducedMotion
    ? undefined
    : {
        duration: mood === 'attacking' ? 0.5 : mood === 'channeling' ? 0.8 : mood === 'happy' ? 0.85 : 2.2,
        repeat: Infinity,
        ease: 'easeInOut' as const,
      };

  return (
    <div
      className={`relative inline-flex items-center justify-center select-none ${className}`}
      style={{ width: size, height: size }}
      aria-label={`${config.name} Crystal Wisp companion (${mood})`}
    >
      <motion.svg
        viewBox="0 0 120 120"
        className="w-full h-full overflow-visible"
        animate={floatAnim}
        transition={floatTransition}
      >
        <defs>
          <radialGradient id={`wisp-core-${uid}`} cx="38%" cy="32%" r="65%">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.98" />
            <stop offset="32%" stopColor={config.bodyColor} stopOpacity="0.96" />
            <stop offset="100%" stopColor="#0f172a" stopOpacity="0.95" />
          </radialGradient>
          <radialGradient id={`wisp-glow-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={config.bodyColor} stopOpacity="0.52" />
            <stop offset="100%" stopColor={config.bodyColor} stopOpacity="0" />
          </radialGradient>
          <linearGradient id={`wing-grad-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.85" />
            <stop offset="100%" stopColor={config.bodyColor} stopOpacity="0.65" />
          </linearGradient>
        </defs>

        {/* Soft Hover Shadow */}
        <ellipse cx="60" cy="110" rx="20" ry="4.5" fill="rgba(0,0,0,0.4)" />

        {/* Ambient Crystal Glow */}
        <circle cx="60" cy="58" r="46" fill={`url(#wisp-glow-${uid})`} />

        {/* Channeling Energy Ring */}
        {(mood === 'channeling' || mood === 'attacking') && (
          <circle
            cx="60"
            cy="58"
            r="41"
            fill="none"
            stroke={config.eyeColor}
            strokeWidth="2.2"
            strokeDasharray="10 6"
            opacity="0.9"
          />
        )}

        {config.auraEffect === 'halo' && (
          <ellipse
            cx="60"
            cy="24"
            rx="22"
            ry="6"
            fill="none"
            stroke={config.eyeColor}
            strokeWidth="2.2"
            opacity="0.95"
          />
        )}
        {config.auraEffect === 'prism' && (
          <g opacity="0.85">
            <polygon
              points="60,9 102,58 60,104 18,58"
              fill="none"
              stroke={config.eyeColor}
              strokeWidth="1.7"
              strokeDasharray="6 4"
            />
            <polygon points="60,14 64,20 60,26 56,20" fill={config.eyeColor} />
          </g>
        )}
        {config.auraEffect === 'sparkles' && (
          <g fill={config.eyeColor}>
            <path d="M18 38 L21 43 L26 46 L21 49 L18 54 L15 49 L10 46 L15 43 Z" />
            <path d="M100 32 L102 36 L106 38 L102 40 L100 44 L98 40 L94 38 L98 36 Z" />
            <circle cx="24" cy="82" r="2.3" />
            <circle cx="96" cy="80" r="2.6" />
          </g>
        )}

        {/* Dual-Layered Translucent Crystal Wing-Fins */}
        <g>
          <path
            d="M31 54 C13 40, 10 64, 24 70 C29 66, 33 60, 31 54 Z"
            fill={`url(#wing-grad-${uid})`}
            stroke="#e2e8f0"
            strokeWidth="1.4"
          />
          <path
            d="M33 64 C20 64, 18 78, 29 80 C33 76, 35 70, 33 64 Z"
            fill={config.bodyColor}
            fillOpacity="0.65"
            stroke="#e2e8f0"
            strokeWidth="1.1"
          />
          <path
            d="M89 54 C107 40, 110 64, 96 70 C91 66, 87 60, 89 54 Z"
            fill={`url(#wing-grad-${uid})`}
            stroke="#e2e8f0"
            strokeWidth="1.4"
          />
          <path
            d="M87 64 C100 64, 102 78, 91 80 C87 76, 85 70, 87 64 Z"
            fill={config.bodyColor}
            fillOpacity="0.65"
            stroke="#e2e8f0"
            strokeWidth="1.1"
          />
        </g>

        {/* Floating Wisp Flame Tail */}
        <path
          d="M49 82 Q60 102 71 82 Q60 90 49 82 Z"
          fill={config.bodyColor}
          stroke="#ffffff"
          strokeOpacity="0.45"
          strokeWidth="1"
        />

        {/* Main Faceted Astral Orb Body */}
        <circle
          cx="60"
          cy="58"
          r="28"
          fill={`url(#wisp-core-${uid})`}
          stroke="#ffffff"
          strokeOpacity="0.72"
          strokeWidth="2"
        />
        {/* Inner Facet Star-Rune */}
        <polygon
          points="60,34 65,42 60,46 55,42"
          fill="#ffffff"
          fillOpacity="0.32"
        />
        <ellipse cx="48" cy="43" rx="9" ry="5" fill="#ffffff" opacity="0.38" transform="rotate(-24 48 43)" />

        {/* Expressive Anime Eyes */}
        {mood === 'happy' ? (
          <>
            <path d="M45 58 Q50 51 55 58" fill="none" stroke="#020617" strokeWidth="3.2" strokeLinecap="round" />
            <path d="M65 58 Q70 51 75 58" fill="none" stroke="#020617" strokeWidth="3.2" strokeLinecap="round" />
            <path d="M45 58 Q50 52 55 58" fill="none" stroke={config.eyeColor} strokeWidth="1.6" strokeLinecap="round" />
            <path d="M65 58 Q70 52 75 58" fill="none" stroke={config.eyeColor} strokeWidth="1.6" strokeLinecap="round" />
          </>
        ) : mood === 'attacking' || mood === 'channeling' ? (
          <>
            <polygon points="44,53 56,57 46,62" fill={config.eyeColor} stroke="#020617" strokeWidth="1.4" />
            <polygon points="76,53 64,57 74,62" fill={config.eyeColor} stroke="#020617" strokeWidth="1.4" />
          </>
        ) : mood === 'alert' ? (
          <>
            <circle cx="50" cy="57" r="5.5" fill="#020617" />
            <circle cx="70" cy="57" r="5.5" fill="#020617" />
            <circle cx="50" cy="57" r="3.4" fill={config.eyeColor} />
            <circle cx="70" cy="57" r="3.4" fill={config.eyeColor} />
            <circle cx="51.8" cy="55" r="1.6" fill="#ffffff" />
            <circle cx="71.8" cy="55" r="1.6" fill="#ffffff" />
          </>
        ) : (
          <>
            <ellipse cx="50" cy="57" rx="4.6" ry="5.8" fill="#020617" />
            <ellipse cx="70" cy="57" rx="4.6" ry="5.8" fill="#020617" />
            <ellipse cx="50" cy="57.6" rx="2.9" ry="3.8" fill={config.eyeColor} />
            <ellipse cx="70" cy="57.6" rx="2.9" ry="3.8" fill={config.eyeColor} />
            <circle cx="51.8" cy="54.8" r="1.6" fill="#ffffff" />
            <circle cx="71.8" cy="54.8" r="1.6" fill="#ffffff" />
            <circle cx="48.5" cy="59.8" r="0.8" fill="#ffffff" />
            <circle cx="68.5" cy="59.8" r="0.8" fill="#ffffff" />
          </>
        )}

        {/* Blush & Mouth */}
        <ellipse cx="41" cy="64" rx="3.6" ry="1.8" fill="#fb7185" opacity="0.48" />
        <ellipse cx="79" cy="64" rx="3.6" ry="1.8" fill="#fb7185" opacity="0.48" />
        {mood === 'thinking' ? (
          <path d="M56 68 L64 67" stroke="#020617" strokeWidth="2.2" strokeLinecap="round" />
        ) : (
          <path d="M56 67 Q60 70.5 64 67" fill="none" stroke="#020617" strokeWidth="2.2" strokeLinecap="round" />
        )}

        {/* Companion Accessories */}
        {config.accessory === 'mini-visor' && (
          <rect
            x="40"
            y="50"
            width="40"
            height="13"
            rx="6"
            fill={config.eyeColor}
            fillOpacity="0.36"
            stroke={config.eyeColor}
            strokeWidth="1.7"
          />
        )}
        {config.accessory === 'star-crown' && (
          <path
            d="M47 32 L53 20 L60 27 L67 20 L73 32 Z"
            fill="#fbbf24"
            stroke="#020617"
            strokeWidth="1.4"
          />
        )}
        {config.accessory === 'ribbon' && (
          <g transform="translate(60, 82)">
            <polygon points="0,0 -11,-6 -11,6" fill="#f472b6" stroke="#020617" strokeWidth="1.1" />
            <polygon points="0,0 11,-6 11,6" fill="#f472b6" stroke="#020617" strokeWidth="1.1" />
            <circle cx="0" cy="0" r="3.1" fill="#fdf2f8" />
          </g>
        )}
      </motion.svg>
    </div>
  );
}
