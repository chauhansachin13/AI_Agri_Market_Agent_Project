import { resetTilt, tiltCard } from './motion/pointer.js';

const formatPrice = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

const TREND_MARK = {
  upward: { glyph: '▲', className: 'text-mandi-600', en: 'Rising', hi: 'बढ़ रहा', drift: 'up' },
  downward: { glyph: '▼', className: 'text-red-600', en: 'Falling', hi: 'घट रहा', drift: 'down' },
  stable: { glyph: '▬', className: 'text-amber-600', en: 'Steady', hi: 'एक जैसा' },
};

/** Freshness matters: Agmarknet can lag 24-48 hours in some states (§6.2). */
function freshness(arrivalDate) {
  if (!arrivalDate) return null;
  const reported = new Date(arrivalDate);
  if (Number.isNaN(reported.getTime())) return null;
  const days = Math.floor((Date.now() - reported.getTime()) / 86400000);
  if (days <= 0) return { en: 'Today', hi: 'आज', stale: false };
  if (days === 1) return { en: 'Yesterday', hi: 'कल', stale: false };
  return { en: `${days} days old`, hi: `${days} दिन पुराना`, stale: days > 2 };
}

export default function MandiCard({ record, trend, best = false, index = 0 }) {
  if (!record) return null;

  const mark = TREND_MARK[trend] || null;
  const age = freshness(record.arrival_date);

  return (
    <article
      data-testid="mandi-card"
      onPointerMove={tiltCard}
      onPointerLeave={resetTilt}
      className={`surface card-hover spotlight animate-fade-up relative p-4 transition-transform duration-200 ease-out ${
        best ? 'ring-glow shadow-glow' : ''
      }`}
      style={{ animationDelay: `${Math.min(index * 45, 360)}ms` }}
    >
      {best && (
        <span className="chip absolute -top-2.5 right-3 z-10 overflow-hidden bg-gradient-to-r from-mandi-600 to-mandi-500 text-white shadow-glow">
          <span aria-hidden="true">👑</span>
          Best price · सबसे अच्छा भाव
          <span
            aria-hidden="true"
            className="absolute inset-y-0 left-0 w-1/3 animate-shine bg-gradient-to-r from-transparent via-white/40 to-transparent"
          />
        </span>
      )}

      <header>
        <h3 className="truncate text-base font-semibold" title={record.market}>
          {record.market}
        </h3>
        <p className="muted text-xs">
          {record.district}, {record.state}
        </p>
      </header>

      <div className="mt-3 flex items-baseline gap-2">
        <span className="text-2xl font-bold text-mandi-700 dark:text-mandi-300">
          ₹{formatPrice(record.modal_price)}
        </span>
        <span className="muted text-xs">/ quintal</span>
        {mark && (
          <span className={`ml-auto text-sm font-semibold ${mark.className}`} title={mark.en}>
            <span
              aria-hidden="true"
              className={`inline-block ${
                mark.drift === 'up'
                  ? 'animate-[float_2.4s_ease-in-out_infinite]'
                  : mark.drift === 'down'
                    ? 'animate-[sink_2.4s_ease-in-out_infinite]'
                    : ''
              }`}
            >
              {mark.glyph}
            </span>{' '}
            {mark.en}
          </span>
        )}
      </div>

      <dl className="muted mt-2 flex gap-4 text-xs">
        <div>
          <dt className="inline">Min </dt>
          <dd className="inline font-medium">₹{formatPrice(record.min_price)}</dd>
        </div>
        <div>
          <dt className="inline">Max </dt>
          <dd className="inline font-medium">₹{formatPrice(record.max_price)}</dd>
        </div>
      </dl>

      <footer className="muted mt-3 flex items-center justify-between text-2xs">
        <span className="opacity-60">{record.commodity}</span>
        {age && (
          <span
            className={
              age.stale
                ? 'chip bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200'
                : 'opacity-60'
            }
            title={record.arrival_date}
          >
            {age.en}
          </span>
        )}
      </footer>
    </article>
  );
}
