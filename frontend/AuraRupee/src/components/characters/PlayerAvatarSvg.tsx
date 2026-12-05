import { useId } from 'react';
import { motion } from 'motion/react';
import type { AvatarConfig, AvatarPose } from '../../types/aurarupee';

interface PlayerAvatarSvgProps {
  config: AvatarConfig;
  pose?: AvatarPose;
  size?: number;
  facing?: 'left' | 'right';
  reducedMotion?: boolean;
  className?: string;
}

export function PlayerAvatarSvg({
  config,
  pose = 'idle',
  size = 120,
  facing = 'right',
  reducedMotion = false,
  className = '',
}: PlayerAvatarSvgProps) {
  const uid = useId().replace(/:/g, '');
  const isMoving = pose === 'walking' || pose === 'running';
  const isCelebration = pose === 'victory' || pose === 'celebration';

  const bodyAnim = reducedMotion
    ? {}
    : pose === 'running'
      ? { y: [0, -6, 0, -6, 0], rotate: [0, 4, 0, -3, 0] }
      : pose === 'walking'
        ? { y: [0, -3.5, 0, -3.5, 0] }
        : isCelebration
          ? { y: [0, -10, 0], scale: [1, 1.05, 1] }
          : pose === 'surprise'
            ? { y: [0, -8, 0], scale: [1, 1.06, 1] }
            : { y: [0, -2.5, 0] };

  const bodyTransition = reducedMotion
    ? undefined
    : {
        duration: pose === 'running' ? 0.42 : pose === 'walking' ? 0.68 : isCelebration ? 0.85 : 2.5,
        repeat: Infinity,
        ease: 'easeInOut' as const,
      };

  const jacketAccent =
    config.template === 'vanguard'
      ? '#22d3ee'
      : config.template === 'scholar'
        ? '#fbbf24'
        : '#e879f9';

  return (
    <div
      className={`relative inline-flex items-center justify-center select-none ${className}`}
      style={{
        width: size,
        height: size,
        transform: facing === 'left' ? 'scaleX(-1)' : undefined,
      }}
      aria-label={`${config.name} avatar (${pose})`}
    >
      <motion.svg
        viewBox="0 0 130 150"
        className="w-full h-full overflow-visible"
        animate={bodyAnim}
        transition={bodyTransition}
      >
        <defs>
          <radialGradient id={`aura-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={config.outfitColor} stopOpacity="0.45" />
            <stop offset="65%" stopColor={jacketAccent} stopOpacity="0.18" />
            <stop offset="100%" stopColor={jacketAccent} stopOpacity="0" />
          </radialGradient>
          <linearGradient id={`coat-${uid}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor={config.outfitColor} />
            <stop offset="100%" stopColor="#0f172a" />
          </linearGradient>
          <linearGradient id={`hair-${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={config.hairColor} />
            <stop offset="100%" stopColor="#1e1b4b" stopOpacity="0.85" />
          </linearGradient>
        </defs>

        {/* Ground Shadow */}
        <ellipse cx="65" cy="140" rx="28" ry="6.5" fill="rgba(0,0,0,0.48)" />

        {/* Aura Effects */}
        {config.auraEffect === 'pulse-ring' && (
          <g>
            <circle cx="65" cy="80" r="52" fill={`url(#aura-${uid})`} />
            <ellipse
              cx="65"
              cy="132"
              rx="36"
              ry="9"
              fill="none"
              stroke={jacketAccent}
              strokeWidth="1.8"
              strokeDasharray="8 5"
              opacity="0.85"
            />
          </g>
        )}
        {config.auraEffect === 'starlight' && (
          <g>
            <circle cx="65" cy="78" r="50" fill={`url(#aura-${uid})`} />
            <path d="M20 48 L24 55 L31 59 L24 63 L20 70 L16 63 L9 59 L16 55 Z" fill={jacketAccent} opacity="0.9" />
            <path d="M108 38 L111 44 L117 47 L111 50 L108 56 L105 50 L99 47 L105 44 Z" fill="#fef08a" opacity="0.92" />
            <circle cx="24" cy="108" r="2.6" fill="#fff" opacity="0.75" />
            <circle cx="105" cy="102" r="2.2" fill={jacketAccent} opacity="0.8" />
          </g>
        )}
        {config.auraEffect === 'orbit-shards' && (
          <g>
            <circle cx="65" cy="78" r="48" fill={`url(#aura-${uid})`} />
            <ellipse
              cx="65"
              cy="86"
              rx="54"
              ry="19"
              fill="none"
              stroke={jacketAccent}
              strokeWidth="1.6"
              opacity="0.65"
            />
            <polygon points="10,82 18,74 23,84 15,91" fill={jacketAccent} stroke="#fff" strokeWidth="0.7" />
            <polygon points="110,76 118,68 121,80 113,85" fill={config.outfitColor} stroke="#fff" strokeWidth="0.7" />
          </g>
        )}

        {/* Flowing Anime Scarf / Cape */}
        {config.template === 'phantom' ? (
          <path
            d="M40 64 L18 118 L48 110 L65 120 L86 110 L110 118 L90 64 Z"
            fill="#1e1b4b"
            stroke={jacketAccent}
            strokeWidth="1.4"
          />
        ) : (
          <path
            d="M44 65 L24 88 L35 93 L50 72 Z"
            fill={jacketAccent}
            fillOpacity="0.85"
            stroke="#0f172a"
            strokeWidth="1.2"
          />
        )}

        {/* Legs & Futuristic Knee Boots */}
        <g>
          <path
            d={isMoving ? 'M50 104 L41 134 L52 135 L58 104 Z' : 'M51 104 L47 134 L57 134 L60 104 Z'}
            fill="#1e293b"
            stroke="#020617"
            strokeWidth="1.6"
          />
          <path
            d={isMoving ? 'M71 104 L83 132 L92 130 L78 104 Z' : 'M70 104 L73 134 L83 134 L79 104 Z'}
            fill="#1e293b"
            stroke="#020617"
            strokeWidth="1.6"
          />
          {/* Boot Sole & Rim Trim */}
          <rect x={isMoving ? '40' : '46'} y="128" width="12" height="4" rx="2" fill={jacketAccent} />
          <rect x={isMoving ? '80' : '72'} y="128" width="12" height="4" rx="2" fill={jacketAccent} />
          <rect x={isMoving ? '44' : '49'} y="114" width="8" height="2.5" rx="1" fill="#94a3b8" />
          <rect x={isMoving ? '76' : '73'} y="114" width="8" height="2.5" rx="1" fill="#94a3b8" />
        </g>

        {/* Torso / Futuristic Coat */}
        <path
          d="M42 66 C42 58, 88 58, 88 66 L92 106 C80 111, 50 111, 38 106 Z"
          fill={`url(#coat-${uid})`}
          stroke="#020617"
          strokeWidth="1.8"
        />
        {/* Inner Tactical Shirt & Glowing Core Emblem */}
        <path d="M55 62 L65 86 L75 62 Z" fill="#090d1a" />
        <polygon points="65,70 70,76 65,82 60,76" fill={jacketAccent} />
        {/* Lapels & Collar Highlights */}
        <path
          d="M46 64 L54 78 L65 68 L76 78 L84 64"
          fill="none"
          stroke={jacketAccent}
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {config.template === 'vanguard' && (
          <>
            <path d="M36 67 L46 59 L48 75 Z" fill={jacketAccent} stroke="#0f172a" strokeWidth="1.2" />
            <path d="M94 67 L84 59 L82 75 Z" fill={jacketAccent} stroke="#0f172a" strokeWidth="1.2" />
          </>
        )}
        {config.template === 'scholar' && (
          <path d="M58 84 L65 104 L72 84 Z" fill={jacketAccent} opacity="0.88" />
        )}

        {/* Arms + Gauntlets */}
        {isCelebration ? (
          <>
            <path d="M43 68 L23 42 L31 37 L48 61 Z" fill={config.outfitColor} stroke="#020617" strokeWidth="1.6" />
            <path d="M87 68 L107 42 L99 37 L82 61 Z" fill={config.outfitColor} stroke="#020617" strokeWidth="1.6" />
            <circle cx="27" cy="39" r="4.8" fill={config.skinTone} stroke="#020617" strokeWidth="1.2" />
            <circle cx="103" cy="39" r="4.8" fill={config.skinTone} stroke="#020617" strokeWidth="1.2" />
          </>
        ) : pose === 'thinking' ? (
          <>
            <path d="M43 69 L34 94 L42 96 L48 73 Z" fill={config.outfitColor} stroke="#020617" strokeWidth="1.6" />
            <path d="M87 69 L92 86 L74 63 L69 68 L82 80 Z" fill={config.outfitColor} stroke="#020617" strokeWidth="1.6" />
            <circle cx="71" cy="63" r="4.6" fill={config.skinTone} stroke="#020617" strokeWidth="1.2" />
          </>
        ) : (
          <>
            <path
              d={isMoving ? 'M43 69 L28 90 L36 94 L48 74 Z' : 'M43 69 L33 95 L41 97 L48 74 Z'}
              fill={config.outfitColor}
              stroke="#020617"
              strokeWidth="1.6"
            />
            <path
              d={isMoving ? 'M87 69 L102 88 L94 92 L82 74 Z' : 'M87 69 L97 95 L89 97 L82 74 Z'}
              fill={config.outfitColor}
              stroke="#020617"
              strokeWidth="1.6"
            />
            {/* Forearm Tech Cuffs */}
            <circle cx={isMoving ? '32' : '37'} cy={isMoving ? '92' : '96'} r="4.6" fill={config.skinTone} stroke="#020617" strokeWidth="1.2" />
            <circle cx={isMoving ? '98' : '93'} cy={isMoving ? '90' : '96'} r="4.6" fill={config.skinTone} stroke="#020617" strokeWidth="1.2" />
          </>
        )}

        {/* Head & Cel-Shaded Anime Face */}
        <g>
          {/* Back Hair Silhouette */}
          {config.hairStyle === 'bob' && (
            <path d="M36 40 C33 58, 38 68, 45 68 L85 68 C92 68, 97 58, 94 40 Z" fill={`url(#hair-${uid})`} stroke="#020617" strokeWidth="1.4" />
          )}
          {config.hairStyle === 'sleek' && (
            <path d="M38 33 C34 52, 38 72, 46 74 L84 74 C92 72, 96 52, 92 33 Z" fill={`url(#hair-${uid})`} stroke="#020617" strokeWidth="1.4" />
          )}
          {config.hairStyle === 'spiky' && (
            <path d="M36 38 L29 31 L39 27 L34 17 L48 20 L65 8 L82 20 L96 17 L91 27 L101 31 L94 38 Z" fill={`url(#hair-${uid})`} stroke="#020617" strokeWidth="1.4" />
          )}

          {/* Face Contour */}
          <path
            d="M44 35 C44 19, 86 19, 86 35 C86 52, 76 62, 65 63 C54 62, 44 52, 44 35 Z"
            fill={config.skinTone}
            stroke="#020617"
            strokeWidth="1.6"
          />
          {/* Subtle Cheek Blush */}
          <ellipse cx="51" cy="48" rx="3.4" ry="1.6" fill="#fb7185" opacity="0.35" />
          <ellipse cx="79" cy="48" rx="3.4" ry="1.6" fill="#fb7185" opacity="0.35" />

          {/* Expressive Anime Eyes + Upper Lash Line */}
          {isCelebration ? (
            <>
              <path d="M51 43 Q56 37 61 43" fill="none" stroke="#0f172a" strokeWidth="2.8" strokeLinecap="round" />
              <path d="M69 43 Q74 37 79 43" fill="none" stroke="#0f172a" strokeWidth="2.8" strokeLinecap="round" />
            </>
          ) : pose === 'surprise' ? (
            <>
              <ellipse cx="56" cy="42" rx="4.5" ry="5.5" fill="#0f172a" />
              <ellipse cx="74" cy="42" rx="4.5" ry="5.5" fill="#0f172a" />
              <circle cx="56" cy="42.5" r="2.8" fill={jacketAccent} />
              <circle cx="74" cy="42.5" r="2.8" fill={jacketAccent} />
              <circle cx="57.5" cy="40" r="1.6" fill="#ffffff" />
              <circle cx="75.5" cy="40" r="1.6" fill="#ffffff" />
            </>
          ) : (
            <>
              {/* Eye Whites & Irises */}
              <ellipse cx="56" cy="43" rx="4.3" ry="5.2" fill="#ffffff" />
              <ellipse cx="74" cy="43" rx="4.3" ry="5.2" fill="#ffffff" />
              <ellipse cx="56" cy="43.4" rx="3.3" ry="4.4" fill="#0f172a" />
              <ellipse cx="74" cy="43.4" rx="3.3" ry="4.4" fill="#0f172a" />
              <ellipse cx="56" cy="44.8" rx="2.1" ry="2.2" fill={jacketAccent} />
              <ellipse cx="74" cy="44.8" rx="2.1" ry="2.2" fill={jacketAccent} />
              {/* Dual Anime Catchlights */}
              <circle cx="57.5" cy="41.2" r="1.5" fill="#ffffff" />
              <circle cx="75.5" cy="41.2" r="1.5" fill="#ffffff" />
              <circle cx="54.5" cy="45.8" r="0.8" fill="#ffffff" />
              <circle cx="72.5" cy="45.8" r="0.8" fill="#ffffff" />
              {/* Upper Eyelash Curve */}
              <path d="M51 39 Q56 36.5 61 39.5" fill="none" stroke="#020617" strokeWidth="2.2" strokeLinecap="round" />
              <path d="M69 39.5 Q74 36.5 79 39" fill="none" stroke="#020617" strokeWidth="2.2" strokeLinecap="round" />
            </>
          )}

          {/* Mouth */}
          {isCelebration ? (
            <path d="M59 52 Q65 57.5 71 52" fill="none" stroke="#020617" strokeWidth="2.2" strokeLinecap="round" />
          ) : pose === 'surprise' ? (
            <circle cx="65" cy="53" r="2.8" fill="#020617" />
          ) : pose === 'thinking' ? (
            <path d="M61 53 L69 51.5" fill="none" stroke="#020617" strokeWidth="2" strokeLinecap="round" />
          ) : (
            <path d="M60 52 Q65 55.5 70 52" fill="none" stroke="#020617" strokeWidth="2" strokeLinecap="round" />
          )}

          {/* Front Hair Bangs + Specular Anime Highlight */}
          {config.hairStyle === 'spiky' && (
            <g>
              <path
                d="M40 38 C39 20, 52 10, 65 11 C78 10, 91 20, 90 38 L83 28 L77 38 L69 24 L62 39 L55 25 L47 37 Z"
                fill={config.hairColor}
                stroke="#020617"
                strokeWidth="1.5"
              />
              <path d="M50 21 Q65 16 80 21" fill="none" stroke="#ffffff" strokeOpacity="0.48" strokeWidth="2.2" strokeLinecap="round" />
            </g>
          )}
          {config.hairStyle === 'sleek' && (
            <g>
              <path
                d="M41 39 C41 18, 53 11, 65 11 C77 11, 89 18, 89 39 C82 28, 71 24, 65 34 C59 24, 48 28, 41 39 Z"
                fill={config.hairColor}
                stroke="#020617"
                strokeWidth="1.5"
              />
              <path d="M50 20 Q65 15 80 20" fill="none" stroke="#ffffff" strokeOpacity="0.45" strokeWidth="2" strokeLinecap="round" />
            </g>
          )}
          {config.hairStyle === 'bob' && (
            <g>
              <path
                d="M41 37 C41 17, 54 11, 65 11 C76 11, 89 17, 89 37 L78 30 L69 34 L61 30 L51 34 Z"
                fill={config.hairColor}
                stroke="#020617"
                strokeWidth="1.5"
              />
              <path d="M51 20 Q65 16 79 20" fill="none" stroke="#ffffff" strokeOpacity="0.45" strokeWidth="2" strokeLinecap="round" />
            </g>
          )}

          {/* Accessories */}
          {config.accessory === 'visor' && (
            <path
              d="M46 37 L84 37 L81 47 L49 47 Z"
              fill={jacketAccent}
              fillOpacity="0.45"
              stroke={jacketAccent}
              strokeWidth="1.8"
            />
          )}
          {config.accessory === 'headset' && (
            <g>
              <path d="M42 38 C42 16, 88 16, 88 38" fill="none" stroke="#e2e8f0" strokeWidth="3" />
              <rect x="38" y="34" width="7" height="14" rx="3.5" fill={jacketAccent} stroke="#020617" strokeWidth="1.2" />
              <rect x="85" y="34" width="7" height="14" rx="3.5" fill={jacketAccent} stroke="#020617" strokeWidth="1.2" />
            </g>
          )}
          {config.accessory === 'crown' && (
            <path
              d="M50 17 L55 5 L65 13 L75 5 L80 17 Z"
              fill="#fbbf24"
              stroke="#020617"
              strokeWidth="1.4"
            />
          )}
        </g>
      </motion.svg>
    </div>
  );
}
