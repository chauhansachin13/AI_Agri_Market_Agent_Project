/**
 * How sure an answer or a trend is (§4.8), as a plain bar.
 *
 * The colour band is deliberately coarse. A farmer needs to know whether to
 * act on the answer, not to read a decimal, so the bar is paired with a plain
 * verdict word in both languages.
 */

const band = (score) => {
  if (score >= 0.75) return { key: 'high', color: '#16a34a', en: 'High', hi: 'ज्यादा भरोसा' };
  if (score >= 0.5)
    return {
      key: 'medium',
      color: '#ca8a04',
      en: 'Moderate',
      hi: 'ठीक-ठाक भरोसा',
    };
  return { key: 'low', color: '#dc2626', en: 'Low', hi: 'कम भरोसा' };
};

function Track({ percent, color, className }) {
  return (
    <div className={`overflow-hidden rounded-full bg-black/10 dark:bg-white/10 ${className}`}>
      <div
        className="h-full origin-left animate-bar-fill rounded-full"
        style={{ width: `${percent}%`, backgroundColor: color }}
      />
    </div>
  );
}

export default function ConfidenceBar({ score = 0, label = 'Confidence', compact = false }) {
  const clamped = Math.min(Math.max(Number(score) || 0, 0), 1);
  const { color, en, hi } = band(clamped);
  const percent = Math.round(clamped * 100);

  if (compact) {
    return (
      <div className="flex items-center gap-2" data-testid="confidence-compact">
        <Track percent={percent} color={color} className="h-2 w-24" />
        <span className="text-xs font-semibold" style={{ color }}>
          {percent}%
        </span>
      </div>
    );
  }

  return (
    <figure className="w-full" data-testid="confidence-gauge">
      <figcaption className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium">{label}</span>
        <span className="text-lg font-bold tabular-nums" style={{ color }}>
          {percent}%
        </span>
      </figcaption>
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={`${percent}% · ${en}`}
      >
        <Track percent={percent} color={color} className="mt-1.5 h-2" />
      </div>
      <p className="mt-1.5 text-sm">
        <span className="font-semibold" style={{ color }}>
          {en}
        </span>
        <span lang="hi" className="muted">
          {' · '}
          {hi}
        </span>
      </p>
    </figure>
  );
}
