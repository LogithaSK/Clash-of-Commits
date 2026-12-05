import type { ThemeId } from '../../types/aurarupee';

interface ThemeBackdropProps {
  theme: ThemeId;
  reducedMotion?: boolean;
}

export function ThemeBackdrop({ theme, reducedMotion = false }: ThemeBackdropProps) {
  return (
    <div
      className="pointer-events-none fixed inset-0 overflow-hidden transition-colors duration-500"
      aria-hidden="true"
    >
      {/* Sky & Atmosphere Layer */}
      {theme === 'neon-cyberpunk' && (
        <svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" className="w-full h-full">
          <defs>
            <linearGradient id="cyber-sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#05030d" />
              <stop offset="55%" stopColor="#140a2b" />
              <stop offset="100%" stopColor="#090617" />
            </linearGradient>
            <radialGradient id="cyber-glow" cx="50%" cy="32%" r="48%">
              <stop offset="0%" stopColor="#a855f7" stopOpacity="0.28" />
              <stop offset="60%" stopColor="#22d3ee" stopOpacity="0.08" />
              <stop offset="100%" stopColor="#05030d" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width="1440" height="900" fill="url(#cyber-sky)" />
          <rect width="1440" height="900" fill="url(#cyber-glow)" />

          {/* Distant Neon Skyscrapers */}
          <g opacity="0.55">
            <rect x="60" y="180" width="90" height="440" fill="#0d081d" stroke="#7e22ce" strokeWidth="1" />
            <rect x="85" y="210" width="18" height="8" fill="#22d3ee" opacity="0.7" />
            <rect x="170" y="120" width="110" height="500" fill="#100a24" stroke="#22d3ee" strokeWidth="1" />
            <rect x="195" y="150" width="60" height="6" fill="#e879f9" opacity="0.8" />
            <rect x="310" y="230" width="80" height="390" fill="#0b071a" stroke="#a855f7" strokeWidth="1" />
            <rect x="1040" y="140" width="120" height="480" fill="#100a24" stroke="#e879f9" strokeWidth="1" />
            <rect x="1070" y="175" width="55" height="6" fill="#22d3ee" opacity="0.8" />
            <rect x="1190" y="200" width="95" height="420" fill="#0d081d" stroke="#22d3ee" strokeWidth="1" />
            <rect x="1305" y="160" width="85" height="460" fill="#120b29" stroke="#a855f7" strokeWidth="1" />
          </g>

          {/* Holographic Floating Signs */}
          <g opacity="0.45">
            <rect x="190" y="250" width="70" height="24" rx="4" fill="none" stroke="#22d3ee" strokeWidth="1.2" />
            <rect x="1080" y="270" width="78" height="22" rx="4" fill="none" stroke="#e879f9" strokeWidth="1.2" />
          </g>
        </svg>
      )}

      {theme === 'fantasy-tech' && (
        <svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" className="w-full h-full">
          <defs>
            <linearGradient id="fantasy-sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#09071a" />
              <stop offset="52%" stopColor="#1c1648" />
              <stop offset="100%" stopColor="#0c0a24" />
            </linearGradient>
            <radialGradient id="fantasy-sun" cx="50%" cy="25%" r="44%">
              <stop offset="0%" stopColor="#fbbf24" stopOpacity="0.25" />
              <stop offset="55%" stopColor="#818cf8" stopOpacity="0.14" />
              <stop offset="100%" stopColor="#09071a" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width="1440" height="900" fill="url(#fantasy-sky)" />
          <rect width="1440" height="900" fill="url(#fantasy-sun)" />

          {/* Floating Islands & Energy Bridges */}
          <g opacity="0.6">
            <path d="M120 260 L260 260 L215 325 L165 325 Z" fill="#1e1b4b" stroke="#fbbf24" strokeWidth="1.2" />
            <polygon points="165,260 190,195 215,260" fill="#312e81" stroke="#c084fc" strokeWidth="1.2" />
            <path d="M1160 230 L1330 230 L1275 305 L1215 305 Z" fill="#1e1b4b" stroke="#fbbf24" strokeWidth="1.2" />
            <polygon points="1220,230 1245,158 1270,230" fill="#312e81" stroke="#fbbf24" strokeWidth="1.2" />
            <path d="M260 264 Q720 185 1160 234" fill="none" stroke="#fbbf24" strokeWidth="1.2" strokeDasharray="8 6" opacity="0.45" />
          </g>
        </svg>
      )}

      {theme === 'underground-city' && (
        <svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" className="w-full h-full">
          <defs>
            <linearGradient id="under-sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#050a0c" />
              <stop offset="55%" stopColor="#0e1b20" />
              <stop offset="100%" stopColor="#070d10" />
            </linearGradient>
            <radialGradient id="under-glow" cx="50%" cy="35%" r="50%">
              <stop offset="0%" stopColor="#2dd4bf" stopOpacity="0.2" />
              <stop offset="65%" stopColor="#fb923c" stopOpacity="0.08" />
              <stop offset="100%" stopColor="#050a0c" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width="1440" height="900" fill="url(#under-sky)" />
          <rect width="1440" height="900" fill="url(#under-glow)" />

          {/* Industrial Arches, Conduits & Research Towers */}
          <g opacity="0.55">
            <path d="M0 150 L280 150 L360 250 L360 900" fill="none" stroke="#1e3a3a" strokeWidth="4" />
            <path d="M1440 150 L1160 150 L1080 250 L1080 900" fill="none" stroke="#1e3a3a" strokeWidth="4" />
            <rect x="85" y="210" width="90" height="380" fill="#0b1518" stroke="#2dd4bf" strokeWidth="1.1" />
            <rect x="1265" y="210" width="90" height="380" fill="#0b1518" stroke="#fb923c" strokeWidth="1.1" />
            <line x1="0" y1="115" x2="1440" y2="115" stroke="#fb923c" strokeWidth="1.5" strokeDasharray="16 12" opacity="0.4" />
          </g>
        </svg>
      )}

      {/* Subtle Ambient Particle Dots (Disabled in Reduced Motion) */}
      {!reducedMotion && (
        <div className="absolute inset-0">
          {[
            { left: '12%', top: '24%', delay: '0s' },
            { left: '28%', top: '68%', delay: '1.2s' },
            { left: '48%', top: '18%', delay: '0.6s' },
            { left: '72%', top: '30%', delay: '1.8s' },
            { left: '84%', top: '62%', delay: '0.9s' },
            { left: '38%', top: '82%', delay: '2.1s' },
          ].map((p, idx) => (
            <span
              key={idx}
              className="absolute w-1.5 h-1.5 rounded-full opacity-45 animate-pulse"
              style={{
                left: p.left,
                top: p.top,
                animationDelay: p.delay,
                backgroundColor:
                  idx % 2 === 0 ? 'var(--accent-primary)' : 'var(--accent-secondary)',
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
