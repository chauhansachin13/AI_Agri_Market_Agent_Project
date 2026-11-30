/**
 * Confidence indicator (§4.8) — a speedometer-style arc.
 *
 * The colour band is deliberately coarse. A farmer needs to know whether to
 * act on the answer, not to read a decimal, so the arc is paired with a plain
 * verdict word in both languages.
 */

const band = (score) => {
  if (score >= 0.75) return { key: 'high', color: '#16a34a', en: 'High', hi: 'ज्यादा भरोसा' };
  if (score >= 0.5) return { key: 'medium', color: '#ca8a04', en: 'Moderate', hi: 'ठीक-ठाक भरोसा' };
  return { key: 'low', color: '#dc2626', en: 'Low', hi: 'कम भरोसा' };
};

export default function ConfidenceBar({ score = 0, label = 'Confidence', compact = false }) {
  const clamped = Math.min(Math.max(Number(score) || 0, 0), 1);
  const { color, en, hi } = band(clamped);
  const percent = Math.round(clamped * 100);

  // Semi-circular arc: 180 degrees of a circle of radius 52.
  const radius = 52;
  const circumference = Math.PI * radius;
  const filled = circumference * clamped;

  if (compact) {
    return (
      <div className="flex items-center gap-2" data-testid="confidence-compact">
        <div className="h-2 w-24 overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
          {/* Grows in with CSS from its real width, so a stalled animation
              can never leave the bar empty. */}
          <div
            className="h-full origin-left animate-[bar-grow_0.7s_cubic-bezier(0.22,1,0.36,1)] rounded-full"
            style={{ width: `${percent}%`, backgroundColor: color }}
          />
        </div>
        <span className="text-xs font-semibold" style={{ color }}>
          {percent}%
        </span>
      </div>
    );
  }

  return (
    <figure className="flex flex-col items-center" data-testid="confidence-gauge">
      <svg width="140" height="86" viewBox="0 0 140 86" role="img" aria-label={`${label}: ${percent}%`}>
        <path
          d="M 18 74 A 52 52 0 0 1 122 74"
          fill="none"
          stroke="currentColor"
          strokeWidth="12"
          strokeLinecap="round"
          className="text-black/10 dark:text-white/10"
        />
        <path
          d="M 18 74 A 52 52 0 0 1 122 74"
          fill="none"
          stroke={color}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference - filled}
          style={{
            '--gauge-from': circumference,
            animation: 'gauge-fill 0.9s cubic-bezier(0.22, 1, 0.36, 1)',
          }}
        />
        {/* A needle that swings up to the score, like a speedometer. */}
        <g
          style={{
            transformBox: 'view-box',
            transformOrigin: '70px 74px',
            transform: `rotate(${clamped * 180 - 90}deg)`,
            animation: 'needle-swing 1s cubic-bezier(0.34, 1.56, 0.64, 1)',
          }}
        >
          <line x1="70" y1="74" x2="70" y2="38" stroke={color} strokeWidth="3" strokeLinecap="round" />
        </g>
        <circle cx="70" cy="74" r="5" fill={color} />
      </svg>
      <figcaption className="-mt-1 text-center">
        <p className="text-2xl font-bold tabular-nums" style={{ color }}>
          {percent}%
        </p>
        <p className="text-sm font-semibold" style={{ color }}>
          {en}
        </p>
        <p lang="hi" className="muted text-xs">
          {hi}
        </p>
      </figcaption>
    </figure>
  );
}
