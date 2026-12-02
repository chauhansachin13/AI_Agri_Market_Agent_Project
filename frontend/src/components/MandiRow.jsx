import { Link } from 'react-router-dom';

import { stagger } from '../motion/stagger.js';
import Icon from './Icon.jsx';
import { freshness } from './MandiCard.jsx';

const rupees = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

/**
 * One mandi on the price board, as a list row: eight mandis fit on a phone
 * screen where two cards did. Rows are ranked by price, the best one first,
 * and tapping a row opens how that price has moved.
 */
export default function MandiRow({ record, rank, best = false }) {
  if (!record) return null;

  const age = freshness(record.arrival_date);
  const params = new URLSearchParams({
    crop: record.commodity || '',
    state: record.state || '',
    district: record.district || '',
  });

  return (
    <li data-testid="mandi-row" className="animate-rise-in" style={stagger(rank - 1)}>
      <Link
        to={`/prices?${params}`}
        className="ripple flex items-center gap-3 px-4 py-3 transition-colors hover:bg-soil-50 active:bg-soil-100 dark:hover:bg-white/[0.03]"
      >
        <span
          aria-hidden="true"
          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold tabular-nums ${
            best
              ? 'bg-navy-700 text-white dark:bg-navy-300 dark:text-navy-950'
              : 'bg-soil-100 text-soil-600 dark:bg-white/[0.08] dark:text-soil-300'
          }`}
        >
          {rank}
        </span>

        <span className="min-w-0 flex-1 leading-tight">
          <span className="block truncate font-semibold" title={record.market}>
            {record.market}
          </span>
          {/* Wraps rather than cuts off: the range is worth a second line. */}
          <span className="muted mt-0.5 block text-xs">
            {record.district} ·{' '}
            <span className="whitespace-nowrap">
              ₹{rupees(record.min_price)}–{rupees(record.max_price)}
            </span>
          </span>
          {(best || age?.stale) && (
            <span className="mt-1 flex flex-wrap gap-1">
              {best && (
                <span className="chip bg-navy-50 text-navy-800 dark:bg-navy-500/15 dark:text-navy-100">
                  <Icon name="check" className="h-3.5 w-3.5" />
                  <span className="sr-only">Best price · </span>
                  <span lang="hi">सबसे अच्छा भाव</span>
                </span>
              )}
              {age?.stale && (
                <span className="chip-harvest" title={record.arrival_date}>
                  {age.en} · {age.hi}
                </span>
              )}
            </span>
          )}
        </span>

        <span className="shrink-0 text-right leading-tight">
          <span className="block text-lg font-bold tabular-nums text-navy-800 dark:text-white">
            ₹{rupees(record.modal_price)}
          </span>
          <span className="chip-mandi mt-1 tabular-nums" lang="hi">
            ₹{(Number(record.modal_price) / 100 || 0).toFixed(2)}/किलो
          </span>
        </span>
        <Icon name="chevronRight" className="h-4 w-4 shrink-0 text-soil-400" />
      </Link>
    </li>
  );
}
