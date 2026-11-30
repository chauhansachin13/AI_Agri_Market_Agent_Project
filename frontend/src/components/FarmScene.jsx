import { useRef } from 'react';

import useInView from './motion/useInView.js';

/**
 * The fields behind the hero: golden hour by day, fireflies by night.
 *
 * Drawn in SVG and moved with CSS, so it costs no download and no JavaScript
 * per frame. Every animated part rests in a sensible pose, so with reduced
 * motion (or before the first frame) it is simply a still landscape. The loops
 * pause while the hero is scrolled out of view.
 */

// A fixed pseudo-random sequence, so the field looks hand-planted but renders
// the same on every visit (and in tests).
function seeded(count, seed) {
  let state = seed;
  return Array.from({ length: count }, () => {
    state = (state * 16807) % 2147483647;
    return (state - 1) / 2147483646;
  });
}

const STALK_RANDOM = seeded(160, 7);
const STALKS = Array.from({ length: 40 }, (_, i) => {
  const r = STALK_RANDOM.slice(i * 4, i * 4 + 4);
  return {
    x: 20 + i * 36 + r[0] * 18,
    height: 52 + r[1] * 38,
    lean: (r[2] - 0.5) * 6,
    // Every other stalk is dropped on phones: half the moving parts, same look.
    mobile: i % 2 === 0,
  };
});

const STAR_RANDOM = seeded(90, 31);
const STARS = Array.from({ length: 28 }, (_, i) => ({
  x: (STAR_RANDOM[i * 3] * 100).toFixed(2),
  y: (STAR_RANDOM[i * 3 + 1] * 58).toFixed(2),
  size: STAR_RANDOM[i * 3 + 2] > 0.8 ? 2.5 : 1.5,
  delay: -(STAR_RANDOM[i * 3 + 2] * 3.2).toFixed(2),
}));

const FIREFLY_RANDOM = seeded(60, 101);
const FIREFLIES = Array.from({ length: 14 }, (_, i) => ({
  x: 60 + FIREFLY_RANDOM[i * 3] * 1320,
  y: 150 + FIREFLY_RANDOM[i * 3 + 1] * 80,
  delay: -(FIREFLY_RANDOM[i * 3 + 2] * 7).toFixed(2),
  duration: 6 + FIREFLY_RANDOM[i * 3 + 2] * 5,
}));

const CLOUDS = [
  { top: '12%', scale: 1, duration: 120, delay: -30, opacity: 0.85 },
  { top: '26%', scale: 0.7, duration: 150, delay: -95, opacity: 0.7 },
  { top: '6%', scale: 0.55, duration: 180, delay: -140, opacity: 0.6 },
];

function Cloud({ scale }) {
  return (
    <svg width={180 * scale} height={70 * scale} viewBox="0 0 180 70" aria-hidden="true">
      <path
        d="M30 62c-16 0-27-10-27-23s11-22 25-22c4-11 15-17 28-17 14 0 25 8 29 20 3-1 6-2 9-2 13 0 23 9 24 20 2 0 4-1 6-1 12 0 22 8 22 18 0 4-1 7-3 7H30z"
        className="fill-white"
      />
    </svg>
  );
}

function Bird({ delay }) {
  return (
    <path
      d="M0 6 Q6 0 12 6 Q18 0 24 6"
      fill="none"
      strokeWidth="2"
      strokeLinecap="round"
      className="origin-center-box animate-[flap_0.6s_ease-in-out_infinite] stroke-soil-700/70"
      style={{ animationDelay: `${delay}s` }}
    />
  );
}

function Stalk({ stalk }) {
  const { x, height, lean, mobile } = stalk;
  return (
    <g
      transform={`translate(${x} 262)`}
      className={mobile ? '' : 'max-sm:hidden'}
    >
      <g>
        <path
          d={`M0 0 Q${lean} ${-height / 2} ${lean * 1.6} ${-height}`}
          fill="none"
          strokeWidth="2.2"
          strokeLinecap="round"
          className="stroke-harvest-600/80 dark:stroke-mandi-700/70"
        />
        <g transform={`translate(${lean * 1.6} ${-height})`}>
          {[0, 1, 2, 3, 4].map((grain) => (
            <ellipse
              key={grain}
              cx={grain % 2 ? 2.6 : -2.6}
              cy={-grain * 4.2}
              rx="2.6"
              ry="4.4"
              transform={`rotate(${grain % 2 ? 22 : -22} ${grain % 2 ? 2.6 : -2.6} ${-grain * 4.2})`}
              className="fill-harvest-500 dark:fill-mandi-600/70"
            />
          ))}
          <ellipse cx="0" cy="-20" rx="2" ry="4" className="fill-harvest-500 dark:fill-mandi-600/70" />
        </g>
      </g>
    </g>
  );
}

export default function FarmScene() {
  const ref = useRef(null);
  const inView = useInView(ref);

  return (
    <div
      ref={ref}
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 -z-10 overflow-hidden ${
        inView ? '' : 'motion-paused'
      }`}
    >
      {/* --- sky: clouds and birds by day, stars by night --------------------- */}
      <div className="absolute inset-0 dark:hidden">
        {CLOUDS.map((cloud, index) => (
          <div
            key={index}
            className="absolute left-0 animate-drift drop-shadow-[0_6px_10px_rgb(16_24_20_/_0.06)]"
            style={{
              top: cloud.top,
              opacity: cloud.opacity,
              animationDuration: `${cloud.duration}s`,
              animationDelay: `${cloud.delay}s`,
            }}
          >
            <Cloud scale={cloud.scale} />
          </div>
        ))}
        <div
          className="absolute left-0 top-[18%] animate-drift"
          style={{ animationDuration: '34s', animationDelay: '-12s' }}
        >
          <svg width="90" height="40" viewBox="0 0 90 40">
            <g transform="translate(0 10)"><Bird delay={0} /></g>
            <g transform="translate(30 0)"><Bird delay={-0.2} /></g>
            <g transform="translate(58 16) scale(0.8)"><Bird delay={-0.4} /></g>
          </svg>
        </div>
      </div>

      {/* Stars in three groups that twinkle out of step: three animated
          layers instead of one per star. */}
      <div className="absolute inset-0 hidden dark:block">
        {[0, 1, 2].map((group) => (
          <div
            key={group}
            className="absolute inset-0 animate-twinkle"
            style={{ animationDelay: `${-group * 1.07}s` }}
          >
            {STARS.filter((_, index) => index % 3 === group).map((star) => (
              <span
                key={`${star.x}-${star.y}`}
                className="absolute rounded-full bg-white"
                style={{ left: `${star.x}%`, top: `${star.y}%`, width: star.size, height: star.size }}
              />
            ))}
          </div>
        ))}
      </div>

      {/* --- ground: sun or moon, three hills, a field of wheat --------------- */}
      <svg
        className="absolute inset-x-0 bottom-0 h-[150px] w-full sm:h-[200px] lg:h-[250px]"
        viewBox="0 0 1440 262"
        preserveAspectRatio="xMidYMax slice"
      >
        <defs>
          <radialGradient id="farm-sun" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#fef3c7" />
            <stop offset="55%" stopColor="#fcd34d" />
            <stop offset="100%" stopColor="#f59e0b" />
          </radialGradient>
          <radialGradient id="farm-moon-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#fef9c3" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#fef9c3" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="farm-field-day" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#fde68a" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#f59e0b" stopOpacity="0.55" />
          </linearGradient>
          <linearGradient id="farm-field-night" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#14532d" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#052e16" stopOpacity="1" />
          </linearGradient>
          <mask id="farm-crescent">
            <rect x="0" y="0" width="1440" height="262" fill="white" />
            <circle cx="1146" cy="62" r="30" fill="black" />
          </mask>
        </defs>

        <g className="dark:hidden">
          {/* Twelve rays placed symmetrically, so their box is centred on the sun. */}
          <g className="origin-center-box animate-spin-slow">
            {Array.from({ length: 12 }, (_, i) => (
              <rect
                key={i}
                x="1127"
                y="40"
                width="6"
                height="34"
                rx="3"
                className="fill-harvest-300/60"
                transform={`rotate(${i * 30} 1130 150)`}
              />
            ))}
          </g>
          <circle cx="1130" cy="150" r="66" fill="url(#farm-sun)" />
        </g>

        <g className="hidden dark:block">
          <circle cx="1130" cy="74" r="80" fill="url(#farm-moon-glow)" />
          <circle cx="1130" cy="74" r="32" className="fill-amber-50" mask="url(#farm-crescent)" />
        </g>

        {/* far hill */}
        <path
          d="M0 150 C160 104 300 120 430 132 C600 148 700 92 880 104 C1040 114 1160 140 1300 118 C1370 108 1410 112 1440 116 L1440 262 L0 262 Z"
          className="fill-mandi-200/60 dark:fill-mandi-900/50"
        />
        {/* a hut and a tree on the far hill */}
        <g className="fill-mandi-700/35 dark:fill-black/40">
          <path d="M318 126 l18 -14 18 14 v14 h-36 z" />
          <rect x="331" y="130" width="8" height="10" className="fill-harvest-300/80 dark:fill-amber-300/80" />
          <circle cx="388" cy="114" r="13" />
          <rect x="386" y="118" width="4" height="18" />
        </g>
        {/* middle hill, with furrows */}
        <path
          d="M0 196 C200 160 340 168 520 180 C700 192 820 150 1000 158 C1180 166 1300 190 1440 170 L1440 262 L0 262 Z"
          className="fill-mandi-300/55 dark:fill-mandi-800/45"
        />
        <g
          fill="none"
          strokeWidth="2"
          strokeDasharray="2 10"
          strokeLinecap="round"
          className="stroke-mandi-600/30 dark:stroke-mandi-400/15"
        >
          <path d="M0 212 C200 180 340 188 520 198 C700 208 820 172 1000 178 C1180 186 1300 206 1440 188" />
          <path d="M0 228 C200 198 340 206 520 214 C700 222 820 190 1000 196 C1180 204 1300 222 1440 206" />
        </g>
        {/* near field */}
        <path
          d="M0 232 C240 214 480 222 720 226 C960 230 1200 216 1440 222 L1440 262 L0 262 Z"
          fill="url(#farm-field-day)"
          className="dark:hidden"
        />
        <path
          d="M0 232 C240 214 480 222 720 226 C960 230 1200 216 1440 222 L1440 262 L0 262 Z"
          fill="url(#farm-field-night)"
          className="hidden dark:block"
        />

      </svg>

      {/* The wheat, in three strips that bend in turn, so the wind visibly
          rolls across the field. Each strip is one composited transform: CSS
          animations on SVG children run on the main thread, and forty
          swaying stalks cost a phone a quarter of every second. */}
      {[0, 1, 2].map((strip) => (
        <svg
          key={strip}
          className="field-strip absolute inset-x-0 bottom-0 h-[150px] w-full sm:h-[200px] lg:h-[250px]"
          viewBox="0 0 1440 262"
          preserveAspectRatio="xMidYMax slice"
          style={{ animationDelay: `${-strip * 1.7}s` }}
        >
          {STALKS.filter((_, index) => index % 3 === strip).map((stalk) => (
            <Stalk key={stalk.x} stalk={stalk} />
          ))}
        </svg>
      ))}

      {/* Fireflies over the field at night: plain elements, so the
          compositor moves them without touching the page. */}
      <div className="absolute inset-x-0 bottom-0 hidden h-[170px] dark:block">
        {FIREFLIES.map((fly, index) => (
          <span
            key={index}
            className="absolute h-1.5 w-1.5 animate-firefly rounded-full bg-lime-200 shadow-[0_0_10px_4px_rgb(190_242_100_/_0.45)]"
            style={{
              left: `${(fly.x / 1440) * 100}%`,
              bottom: `${(262 - fly.y) * 0.55}px`,
              animationDelay: `${fly.delay}s`,
              animationDuration: `${fly.duration}s`,
            }}
          />
        ))}
      </div>
    </div>
  );
}
