import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { stagger } from '../motion/stagger.js';
import Icon from './Icon.jsx';
import { freshness } from './MandiCard.jsx';

const rupees = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

const COLUMNS = [
  { key: 'market', en: 'Mandi', hi: 'मंडी', text: true },
  { key: 'district', en: 'District', hi: 'जिला', text: true },
  { key: 'min_price', en: 'Min', hi: 'न्यूनतम' },
  { key: 'max_price', en: 'Max', hi: 'अधिकतम' },
  { key: 'modal_price', en: 'Price ₹/qtl', hi: 'भाव' },
  { key: 'arrival_date', en: 'Reported', hi: 'तारीख', text: true },
];

export function trendsLink(record) {
  const params = new URLSearchParams({
    crop: record.commodity || '',
    state: record.state || '',
    district: record.district || '',
  });
  return `/prices?${params}`;
}

/**
 * The price board on a wide screen: a table, because a mouse and a wide screen
 * make comparing columns the fast way to read it. Any heading sorts by that
 * column; the rank stays the price rank, so "1" is always the best price.
 * A row opens how that mandi's price has moved. Headings and cells keep the
 * Hindi on a second line, so the whole table fits beside the sidebar on a
 * 1024px laptop without scrolling sideways.
 */
export default function MandiTable({ records }) {
  const navigate = useNavigate();
  const [sort, setSort] = useState({ key: 'modal_price', dir: 'desc' });

  const rank = useMemo(() => {
    const byPrice = [...records].sort((a, b) => b.modal_price - a.modal_price);
    return new Map(byPrice.map((record, index) => [record, index + 1]));
  }, [records]);

  // A row keeps its key and its entrance delay when the order changes, so
  // sorting moves rows instead of rebuilding them and replaying the entrance.
  const arrival = useMemo(
    () =>
      new Map(
        records.map((record, index) => [
          record,
          { key: `${record.market}-${record.arrival_date}-${index}`, index },
        ]),
      ),
    [records],
  );

  const rows = useMemo(() => {
    const column = COLUMNS.find((item) => item.key === sort.key) || COLUMNS[4];
    const value = (record) => record[column.key];
    return [...records].sort((a, b) => {
      const order = column.text
        ? String(value(a) ?? '').localeCompare(String(value(b) ?? ''))
        : (Number(value(a)) || 0) - (Number(value(b)) || 0);
      return sort.dir === 'asc' ? order : -order;
    });
  }, [records, sort]);

  const sortBy = (column) =>
    setSort((current) =>
      current.key === column.key
        ? { key: column.key, dir: current.dir === 'asc' ? 'desc' : 'asc' }
        : { key: column.key, dir: column.text ? 'asc' : 'desc' },
    );

  return (
    <div className="surface overflow-x-auto" data-testid="mandi-table">
      <table className="w-full whitespace-nowrap text-sm">
        <thead className="border-b bg-soil-50 text-left text-xs dark:bg-white/[0.03]">
          <tr>
            <th scope="col" className="w-12 px-3 py-2.5 font-semibold">
              #
            </th>
            {COLUMNS.map((column) => {
              const active = sort.key === column.key;
              return (
                <th
                  key={column.key}
                  scope="col"
                  aria-sort={active ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
                  className={`px-3 py-2 font-semibold ${column.text ? '' : 'text-right'}`}
                >
                  <button
                    type="button"
                    onClick={() => sortBy(column)}
                    title={`Sort by ${column.en} · ${column.hi} के हिसाब से`}
                    className={`inline-flex items-center gap-1 rounded hover:text-navy-700 dark:hover:text-white ${
                      column.text ? 'text-left' : 'flex-row-reverse text-right'
                    }`}
                  >
                    <span className="leading-tight">
                      <span className="block">{column.en}</span>
                      <span lang="hi" className="muted block font-normal">
                        {column.hi}
                      </span>
                    </span>
                    <Icon
                      name={active ? (sort.dir === 'asc' ? 'arrowUp' : 'arrowDown') : 'chevronDown'}
                      className={`h-3.5 w-3.5 ${active ? 'text-navy-700 dark:text-navy-200' : 'opacity-30'}`}
                    />
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map((record) => {
            const place = rank.get(record);
            const { key, index } = arrival.get(record);
            const best = place === 1;
            const age = freshness(record.arrival_date);
            const to = trendsLink(record);
            return (
              <tr
                key={key}
                onClick={() => navigate(to)}
                style={stagger(index, 30)}
                className="animate-rise-in cursor-pointer transition-colors hover:bg-soil-50 dark:hover:bg-white/[0.03]"
                data-testid="mandi-table-row"
              >
                <td className="px-3 py-2.5">
                  <span
                    className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold tabular-nums ${
                      best
                        ? 'bg-navy-700 text-white dark:bg-navy-300 dark:text-navy-950'
                        : 'bg-soil-100 text-soil-600 dark:bg-white/[0.08] dark:text-soil-300'
                    }`}
                  >
                    {place}
                  </span>
                </td>
                <td className="px-3 py-2.5">
                  {/* A real link, so the row can be opened from the keyboard. */}
                  <Link
                    to={to}
                    onClick={(event) => event.stopPropagation()}
                    className="font-semibold hover:underline"
                  >
                    {record.market}
                  </Link>
                  {best && (
                    <span className="chip mt-1 flex w-fit bg-navy-50 text-navy-800 dark:bg-navy-500/15 dark:text-navy-100">
                      <Icon name="check" className="h-3.5 w-3.5" />
                      Best · <span lang="hi">सबसे अच्छा</span>
                    </span>
                  )}
                </td>
                <td className="muted px-3 py-2.5">{record.district}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">₹{rupees(record.min_price)}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">₹{rupees(record.max_price)}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">
                  <span className="block text-base font-bold leading-tight text-navy-800 dark:text-white">
                    ₹{rupees(record.modal_price)}
                  </span>
                  <span className="text-xs font-semibold text-mandi-700 dark:text-mandi-300">
                    ₹{((Number(record.modal_price) || 0) / 100).toFixed(2)}/kg · किलो
                  </span>
                </td>
                <td className="px-3 py-2.5 text-xs leading-tight" title={record.arrival_date}>
                  {/* An old report is in harvest amber, as on the phone's list. */}
                  <span
                    className={
                      age?.stale ? 'font-semibold text-harvest-700 dark:text-harvest-300' : 'muted'
                    }
                  >
                    {age ? (
                      <>
                        <span className="block">{age.en}</span>
                        <span lang="hi" className="block">
                          {age.hi}
                        </span>
                      </>
                    ) : (
                      record.arrival_date
                    )}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
