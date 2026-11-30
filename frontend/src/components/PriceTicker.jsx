import { useEffect, useMemo, useState } from 'react';

import { useAuth } from '../context/AuthContext.jsx';
import useCatalog from '../hooks/useCatalog.js';
import * as api from '../services/api.js';
import useReducedMotion from './motion/useReducedMotion.js';

/**
 * Today's best mandi rate for a few staple crops, rolling past like a market
 * board. Real figures only: if they cannot be fetched the band is not shown,
 * and if they come from the offline reference dataset it says so.
 */
const CROPS = [
  ['Onion', '🧅'],
  ['Potato', '🥔'],
  ['Tomato', '🍅'],
  ['Wheat', '🌾'],
  ['Paddy(Dhan)(Common)', '🌾'],
  ['Maize', '🌽'],
];

// Where to look when the farmer has not told us: the region each language is
// spoken in.
const STATE_FOR_LANGUAGE = {
  mr: 'Maharashtra',
  bn: 'West Bengal',
  ta: 'Tamil Nadu',
};

const CACHE_KEY = 'agri.ticker';
const CACHE_MS = 10 * 60 * 1000;

const rupees = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

function readCache(state) {
  try {
    const cached = JSON.parse(sessionStorage.getItem(CACHE_KEY) || 'null');
    if (cached && cached.state === state && Date.now() - cached.at < CACHE_MS) return cached.items;
  } catch {
    /* no storage: fetch again */
  }
  return null;
}

function writeCache(state, items) {
  try {
    sessionStorage.setItem(CACHE_KEY, JSON.stringify({ state, at: Date.now(), items }));
  } catch {
    /* the next visit simply fetches again */
  }
}

async function fetchRates(state) {
  const settled = await Promise.allSettled(
    CROPS.map(([crop]) => api.mandiPrices({ crop, state, limit: 12 })),
  );
  return settled.flatMap((result, index) => {
    const records = result.status === 'fulfilled' ? result.value?.records || [] : [];
    if (!records.length) return [];
    const best = records.reduce((a, b) => (b.modal_price > a.modal_price ? b : a));
    return [{
      commodity: CROPS[index][0],
      icon: CROPS[index][1],
      price: best.modal_price,
      market: best.market,
      live: best.source === 'agmarknet',
    }];
  });
}

export default function PriceTicker() {
  const { user, language } = useAuth();
  const catalog = useCatalog();
  const reduced = useReducedMotion();
  const state = user?.location?.state || STATE_FOR_LANGUAGE[language] || 'Bihar';
  const [items, setItems] = useState(() => readCache(state));

  useEffect(() => {
    const cached = readCache(state);
    if (cached) {
      setItems(cached);
      return undefined;
    }
    let active = true;
    // After the page has settled: the ticker must never slow the first paint.
    const start = () =>
      fetchRates(state)
        .then((rates) => {
          if (!active) return;
          setItems(rates);
          if (rates.length) writeCache(state, rates);
        })
        .catch(() => active && setItems([]));
    const idle = window.requestIdleCallback
      ? window.requestIdleCallback(start, { timeout: 2500 })
      : window.setTimeout(start, 1200);
    return () => {
      active = false;
      if (window.cancelIdleCallback) window.cancelIdleCallback(idle);
      else window.clearTimeout(idle);
    };
  }, [state]);

  const labelled = useMemo(() => {
    const shown = language === 'auto' ? 'hi' : language;
    return (items || []).map((item) => {
      const crop = catalog.crops.find((c) => c.commodity === item.commodity);
      const label = crop?.labels?.[shown] || crop?.labels?.hi || item.commodity;
      return { ...item, label };
    });
  }, [items, catalog, language]);

  if (!labelled.length) return null;
  const live = labelled.every((item) => item.live);

  const row = (copy) =>
    labelled.map((item) => (
      <li
        key={`${copy}-${item.commodity}`}
        className="flex shrink-0 items-center gap-2 px-5 text-sm"
        aria-hidden={copy === 1 ? 'true' : undefined}
      >
        <span aria-hidden="true">{item.icon}</span>
        <span className="font-medium">{item.label}</span>
        <span className="font-semibold tabular-nums text-mandi-700 dark:text-mandi-300">
          ₹{rupees(item.price)}
        </span>
        <span className="muted text-xs">{item.market}</span>
        <span aria-hidden="true" className="ml-3 text-soil-300 dark:text-soil-700">
          •
        </span>
      </li>
    ));

  return (
    <section
      aria-label={`Today's best mandi rates in ${state}`}
      className="relative border-y bg-[rgb(var(--surface))]"
    >
      <div className="container-page flex items-center gap-3 py-2.5">
        <p className="flex shrink-0 items-center gap-2 text-xs font-semibold">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-pulse-ring rounded-full bg-mandi-500" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-mandi-600" />
          </span>
          <span lang="hi">आज के भाव</span>
          <span className="muted hidden font-normal sm:inline">· {state}, per quintal</span>
          {!live && <span className="chip-harvest">Reference data</span>}
        </p>

        <div
          className="relative min-w-0 flex-1 overflow-hidden"
          style={{
            maskImage: 'linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent)',
            WebkitMaskImage: 'linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent)',
          }}
        >
          {reduced ? (
            <ul className="flex overflow-x-auto">{row(0)}</ul>
          ) : (
            <ul className="flex w-max animate-marquee hover:[animation-play-state:paused]">
              {row(0)}
              {row(1)}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
