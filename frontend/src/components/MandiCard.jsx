import Icon from './Icon.jsx';

const formatPrice = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

export const TREND_MARK = {
  upward: { icon: 'arrowUp', className: 'chip-mandi', en: 'Rising', hi: 'बढ़ रहा' },
  downward: { icon: 'arrowDown', className: 'chip-danger', en: 'Falling', hi: 'घट रहा' },
  stable: { icon: 'flat', className: 'chip-harvest', en: 'Steady', hi: 'एक जैसा' },
};

/** Freshness matters: Agmarknet can lag 24-48 hours in some states (§6.2). */
export function freshness(arrivalDate) {
  if (!arrivalDate) return null;
  const reported = new Date(arrivalDate);
  if (Number.isNaN(reported.getTime())) return null;
  const days = Math.floor((Date.now() - reported.getTime()) / 86400000);
  if (days <= 0) return { en: 'Today', hi: 'आज', stale: false };
  if (days === 1) return { en: 'Yesterday', hi: 'कल', stale: false };
  return { en: `${days} days old`, hi: `${days} दिन पुराना`, stale: days > 2 };
}

export default function MandiCard({ record, trend, best = false }) {
  if (!record) return null;

  const mark = TREND_MARK[trend] || null;
  const age = freshness(record.arrival_date);

  return (
    <article
      data-testid="mandi-card"
      className={`surface card-hover relative p-4 ${
        best ? 'border-navy-600 ring-1 ring-navy-600 dark:border-navy-300 dark:ring-navy-300' : ''
      }`}
    >
      {best && (
        <span className="chip absolute -top-2.5 right-3 z-10 bg-navy-700 text-white dark:bg-navy-300 dark:text-navy-950">
          <Icon name="check" className="h-3.5 w-3.5" />
          Best price · सबसे अच्छा भाव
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
        <span className="text-2xl font-bold tabular-nums text-navy-800 dark:text-white">
          ₹{formatPrice(record.modal_price)}
        </span>
        <span className="muted text-xs">/ quintal</span>
        {mark && (
          <span className={`${mark.className} ml-auto`} title={mark.en}>
            <Icon name={mark.icon} className="h-3.5 w-3.5" />
            {mark.en}
          </span>
        )}
      </div>

      <p className="mt-1">
        <span className="chip-mandi tabular-nums">
          ₹{(Number(record.modal_price) / 100 || 0).toFixed(2)} / kg
        </span>
      </p>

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
