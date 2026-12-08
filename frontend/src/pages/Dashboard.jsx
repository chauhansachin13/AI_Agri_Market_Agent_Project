import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import AskChips from '../components/AskChips.jsx';
import ErrorNote from '../components/ErrorNote.jsx';
import Icon from '../components/Icon.jsx';
import { TREND_MARK, freshness } from '../components/MandiCard.jsx';
import MandiRow from '../components/MandiRow.jsx';
import MandiTable from '../components/MandiTable.jsx';
import PageHeader from '../components/PageHeader.jsx';
import ShareButton from '../components/ShareButton.jsx';
import { CropSelect, DistrictSelect, StateSelect } from '../components/Pickers.jsx';
import useCatalog from '../hooks/useCatalog.js';
import useHomePlace from '../hooks/useHomePlace.js';
import * as api from '../services/api.js';
import { placeHi } from '../data/placeNames.js';
import { priceBoardText } from '../services/share.js';

const isLive = (record) => record.source === 'agmarknet';

/**
 * The price board: choose a crop and a place, and every mandi that reported
 * it is listed, highest price first. Changing a choice reloads the list, so
 * there is no button to find. It opens on the farmer's own district.
 */
export default function Dashboard() {
  const home = useHomePlace();
  const catalog = useCatalog();
  // A crop tapped on the home screen arrives here already chosen.
  const [searchParams] = useSearchParams();
  const startState = searchParams.get('state') || home.state;
  const [crop, setCrop] = useState(searchParams.get('crop') || 'Tomato');
  const [state, setState] = useState(startState);
  const [district, setDistrict] = useState(
    searchParams.get('district') ?? (startState === home.state ? home.district || '' : ''),
  );
  const [records, setRecords] = useState([]);
  // True when the district had no live price, so the whole state is shown.
  const [widened, setWidened] = useState(false);
  const [trend, setTrend] = useState(null);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState(null);
  // Only the newest request may fill the board: a slow answer for the crop
  // chosen before must not overwrite the crop chosen now.
  const latest = useRef(0);

  const load = useCallback(async () => {
    const request = ++latest.current;
    setStatus('loading');
    setError(null);
    try {
      // The trend is supplementary — a price board is still useful without it,
      // so its failure must not blank out the records.
      const [priceResult, trendResult] = await Promise.allSettled([
        api.mandiPrices({
          crop,
          state,
          district: district || undefined,
          limit: 24,
        }),
        api.priceTrend({ crop, state, district: district || undefined }),
      ]);
      if (request !== latest.current) return;
      if (priceResult.status === 'rejected') throw priceResult.reason;

      let shown = priceResult.value.records || [];
      let wider = false;
      if (district && !shown.some(isLive)) {
        // No live price from this district today: the state's live prices
        // are worth more than reference data for the district.
        const statewide = await api
          .mandiPrices({ crop, state, limit: 24 })
          .then((result) => result?.records || [])
          .catch(() => []);
        if (request !== latest.current) return;
        if (statewide.some(isLive)) {
          shown = statewide;
          wider = true;
        }
      }

      setRecords(shown);
      setWidened(wider);
      setTrend(trendResult.status === 'fulfilled' ? trendResult.value : null);
      setStatus('ready');
    } catch (caught) {
      if (request !== latest.current) return;
      setError(caught.message);
      setStatus('error');
    }
  }, [crop, state, district]);

  useEffect(() => {
    load();
  }, [load]);

  const sorted = [...records].sort((a, b) => b.modal_price - a.modal_price);
  const mark = TREND_MARK[trend?.direction] || null;
  const live = sorted.length > 0 && sorted.every((record) => record.source === 'agmarknet');
  const newest = sorted.reduce(
    (found, record) =>
      String(record.arrival_date || '') > found ? String(record.arrival_date) : found,
    '',
  );
  const age = freshness(newest);
  const firstLoad = status === 'loading' && sorted.length === 0;

  const cropHi = catalog?.crops?.find((item) => item.commodity === crop)?.labels?.hi || crop;

  return (
    <div className="container-page py-4 lg:py-8">
      <PageHeader title="Mandi prices" hi="आसपास की मंडियों के ताज़ा भाव" />

      {/* The choices sit in one row above the board on a wide screen, so the
          table gets the full width and every column shows without scrolling. */}
      <div className="grid grid-cols-1 gap-4">
        <form
          aria-label="Crop and place · फसल और जगह"
          className="surface grid grid-cols-2 gap-3 p-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)]"
          onSubmit={(event) => {
            event.preventDefault();
            load();
          }}
        >
          <label className="col-span-2 block text-sm lg:col-span-1">
            <span className="label">Crop · फसल</span>
            <CropSelect catalog={catalog} value={crop} onChange={setCrop} />
          </label>

          <label className="block min-w-0 text-sm">
            <span className="label">State · राज्य</span>
            <StateSelect
              catalog={catalog}
              value={state}
              onChange={(next) => {
                setState(next);
                setDistrict(''); // a district belongs to its state
              }}
            />
          </label>

          <label className="block min-w-0 text-sm">
            <span className="label">District · जिला</span>
            <DistrictSelect
              catalog={catalog}
              state={state}
              value={district}
              onChange={setDistrict}
              emptyLabel="All · सभी"
            />
          </label>
        </form>

        <section aria-labelledby="board-title" className="min-w-0">
          <div className="mb-2 flex flex-wrap items-center gap-2 pl-1">
            <h2 id="board-title" className="text-sm font-semibold">
              Highest price first · <span lang="hi">सबसे ऊँचा भाव पहले</span>
            </h2>
            {mark && (
              <span className={mark.className}>
                <Icon name={mark.icon} className="h-3.5 w-3.5" />
                {mark.en} · {mark.hi}
              </span>
            )}
            {sorted.length > 0 && !live && (
              <span className="chip-harvest" lang="hi">
                संदर्भ डेटा
              </span>
            )}
            <div className="ml-auto flex items-center gap-1 print:hidden">
              <Link
                to={`/alerts?crop=${encodeURIComponent(crop)}`}
                title="Tell me when the price reaches a figure · भाव पहुँचे तो बताएँ"
                className="btn-ghost min-h-[2.25rem] shrink-0 whitespace-nowrap px-3 py-1.5 text-xs"
              >
                <Icon name="bell" className="h-4 w-4" />
                Alert · <span lang="hi">अलर्ट</span>
              </Link>
              {sorted.length > 0 && (
                <ShareButton
                  title={`${crop} mandi prices`}
                  text={priceBoardText({ crop, cropHi, state, district, records: sorted, live })}
                  className="btn-ghost min-h-[2.25rem] shrink-0 whitespace-nowrap px-3 py-1.5 text-xs"
                />
              )}
              {sorted.length > 0 && (
                <button
                  type="button"
                  onClick={() => window.print()}
                  title="Print this list · यह सूची प्रिंट करें"
                  className="btn-ghost hidden min-h-[2.25rem] shrink-0 px-3 py-1.5 text-xs lg:inline-flex"
                >
                  <Icon name="print" className="h-4 w-4" />
                  Print
                </button>
              )}
              <button
                type="button"
                onClick={load}
                disabled={status === 'loading'}
                aria-label="Refresh prices · भाव फिर से लाएँ"
                title="Refresh prices · भाव फिर से लाएँ"
                className="flex h-10 w-10 items-center justify-center rounded-full text-navy-700 transition-colors hover:bg-soil-200/70 disabled:opacity-60 dark:text-navy-200 dark:hover:bg-white/10"
              >
                <Icon
                  name="refresh"
                  className={`h-5 w-5 ${status === 'loading' ? 'animate-spin' : ''}`}
                />
              </button>
            </div>
          </div>

          {status === 'error' && (
            <ErrorNote
              title="Could not load prices"
              hi="भाव नहीं मिल सके। इंटरनेट जाँचकर फिर कोशिश करें।"
              detail={error}
              onRetry={load}
            />
          )}

          {firstLoad && (
            <ul
              aria-label="Loading prices · भाव आ रहे हैं"
              className="surface divide-y overflow-hidden"
            >
              {[0, 1, 2, 3, 4].map((index) => (
                <li key={index} className="flex items-center gap-3 px-4 py-3">
                  <span className="skeleton h-8 w-8 rounded-full" />
                  <span className="flex-1 space-y-1.5">
                    <span className="skeleton block h-3.5 w-2/3" />
                    <span className="skeleton block h-3 w-1/3" />
                  </span>
                  <span className="skeleton h-6 w-16" />
                </li>
              ))}
            </ul>
          )}

          {status === 'ready' && sorted.length === 0 && (
            <div className="surface p-8 text-center text-sm">
              <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200">
                <Icon name="prices" />
              </span>
              <p>No mandi reported this crop here on the latest day.</p>
              <p lang="hi" className="muted mt-1">
                इस जगह आज इस फसल का भाव नहीं आया। दूसरा जिला या फसल चुनकर देखें।
              </p>
            </div>
          )}

          {widened && sorted.length > 0 && (
            <p className="mb-2 px-1 text-sm" role="note">
              No live {crop.split('(')[0]} price from {district} today, so every {state} mandi
              that reported it is shown.{' '}
              <span lang="hi" className="muted">
                {placeHi(district)} से आज {cropHi} का लाइव भाव नहीं आया, इसलिए पूरे {placeHi(state)}{' '}
                की मंडियाँ दिखाई हैं।
              </span>
            </p>
          )}

          {sorted.length > 0 && (
            <>
              {/* A list on a phone, a sortable table on a wide screen. */}
              <ul
                className={`surface divide-y overflow-hidden transition-opacity lg:hidden print:hidden ${
                  status === 'loading' ? 'opacity-60' : ''
                }`}
                aria-busy={status === 'loading'}
              >
                {sorted.map((record, index) => (
                  <MandiRow
                    key={`${record.market}-${record.arrival_date}-${index}`}
                    record={record}
                    rank={index + 1}
                    best={index === 0}
                  />
                ))}
              </ul>
              <div
                className={`hidden transition-opacity lg:block print:block ${status === 'loading' ? 'opacity-60' : ''}`}
                aria-busy={status === 'loading'}
              >
                <MandiTable records={sorted} />
              </div>
              <p className="muted mt-2 px-1 text-xs">
                {sorted.length} mandis · ₹ per quintal · प्रति क्विंटल
                {age ? ` · ${age.en} · ${age.hi}` : ''}
              </p>

              <AskChips crop={crop} cropHi={cropHi} place={district || state} className="mt-5" />
            </>
          )}
        </section>
      </div>
    </div>
  );
}
