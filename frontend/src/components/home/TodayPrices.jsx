import { Link } from 'react-router-dom';

import { useAuth } from '../../context/AuthContext.jsx';
import { placeHi } from '../../data/placeNames.js';
import useCatalog from '../../hooks/useCatalog.js';
import useTodayRates from '../../hooks/useTodayRates.js';
import { stagger } from '../../motion/stagger.js';
import { firstLetter } from '../../utils/text.js';
import Icon from '../Icon.jsx';

const rupees = (value, digits = 0) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(
    Number(value) || 0,
  );

export default function TodayPrices({ state, district = null }) {
  const { language } = useAuth();
  const catalog = useCatalog();
  const rows = useTodayRates(state, district);
  const shown = language === 'auto' || language === 'bho' || language === 'mai' ? 'hi' : language;

  // Nothing to show is shown as nothing: never a placeholder price.
  if (Array.isArray(rows) && rows.length === 0) return null;
  const live = rows?.every((row) => row.live);
  // The district's own mandis come first; a crop it had no live price for
  // today is shown from elsewhere in the state, under that district's name.
  const allHere = Boolean(district) && rows?.every((row) => row.district === district);
  const where = placeHi(allHere ? district : state);

  return (
    <section className="surface overflow-hidden" aria-labelledby="today-title">
      <header className="flex items-center gap-2 px-4 pb-2 pt-4">
        <div className="min-w-0 flex-1 leading-tight">
          <h2 id="today-title" className="text-base" lang="hi">आज के भाव</h2>
          <p className="muted text-xs" lang="hi">
            {where} की सबसे अच्छी मंडी · ₹ प्रति क्विंटल
          </p>
        </div>
        {rows && !live && <span className="chip-harvest" lang="hi">संदर्भ डेटा</span>}
        <Link to="/dashboard" className="flex items-center text-sm font-semibold text-navy-700 dark:text-navy-200">
          <span lang="hi">सब देखें</span>
          <Icon name="chevronRight" className="h-4 w-4" />
        </Link>
      </header>

      {rows === null ? (
        <ul aria-label="Loading prices" className="space-y-2 px-4 pb-4">
          {[0, 1, 2].map((index) => (
            <li key={index} className="skeleton h-14" />
          ))}
        </ul>
      ) : (
        <ul className="divide-y">
          {rows.map((row, index) => {
            const crop = catalog.crops.find((item) => item.commodity === row.commodity);
            const label = crop?.labels?.[shown] || crop?.labels?.hi || row.commodity;
            const english = crop?.labels?.en || row.commodity.split('(')[0];
            return (
              <li key={row.commodity} className="animate-rise-in" style={stagger(index)}>
                <Link
                  to={`/dashboard?crop=${encodeURIComponent(row.commodity)}`}
                  className="ripple flex items-center gap-3 px-4 py-3 transition-colors hover:bg-soil-50 active:bg-soil-100 dark:hover:bg-white/[0.03]"
                >
                  {/* The first letter of the crop's name, as a contact list shows a
                      person's: quicker to scan than a picture. */}
                  <span
                    aria-hidden="true"
                    className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-harvest-100 text-lg font-bold text-harvest-700 dark:bg-harvest-500/15 dark:text-harvest-300"
                  >
                    {firstLetter(label)}
                  </span>
                  <span className="min-w-0 flex-1 leading-tight">
                    <span className="block font-semibold" lang={shown}>{label}</span>
                    <span className="muted block truncate text-xs">
                      {label !== english ? `${english} · ` : ''}
                      {row.market}
                      {district && row.district && row.district !== district && row.district !== row.market
                        ? `, ${row.district}`
                        : ''}
                    </span>
                  </span>
                  <span className="text-right leading-tight">
                    <span className="block text-lg font-bold tabular-nums text-navy-800 dark:text-white">
                      ₹{rupees(row.price)}
                    </span>
                    <span className="chip-mandi mt-1 tabular-nums" lang="hi">
                      ₹{rupees(row.price / 100, 2)}/किलो
                    </span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
