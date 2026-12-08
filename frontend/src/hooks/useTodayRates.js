import { useEffect, useState } from 'react';

import * as api from '../services/api.js';

/**
 * Today's best mandi rate for a few staple crops, in the farmer's district
 * first. Real figures only: `null` while loading, `[]` when nothing could be
 * fetched (so nothing is shown, never an invented rate), and each row says
 * whether it is live and which district it is from.
 */
export const STAPLES = ['Onion', 'Potato', 'Tomato', 'Wheat', 'Paddy(Dhan)(Common)', 'Maize'];

const CACHE_KEY = 'agri.todayRates';
const CACHE_MS = 10 * 60 * 1000;

const isLive = (record) => record.source === 'agmarknet';

function readCache(state, district) {
  try {
    const cached = JSON.parse(sessionStorage.getItem(CACHE_KEY) || 'null');
    if (
      cached &&
      cached.state === state &&
      (cached.district || null) === (district || null) &&
      Date.now() - cached.at < CACHE_MS
    ) {
      return cached.rows;
    }
  } catch {
    /* no storage: fetch again */
  }
  return null;
}

function writeCache(state, district, rows) {
  try {
    sessionStorage.setItem(
      CACHE_KEY,
      JSON.stringify({ state, district: district || null, at: Date.now(), rows }),
    );
  } catch {
    /* the next visit simply fetches again */
  }
}

const recordsOf = (request) => request.then((result) => result?.records || []).catch(() => []);

/**
 * The best record for one crop: the district's own mandis first. When the
 * district has no live price today, the state's best live one is worth more
 * than reference data for the district.
 */
async function bestFor(crop, state, district) {
  let records = district ? await recordsOf(api.mandiPrices({ crop, state, district, limit: 12 })) : [];
  if (!records.some(isLive)) {
    const statewide = await recordsOf(api.mandiPrices({ crop, state, limit: 12 }));
    if (statewide.some(isLive) || !records.length) records = statewide;
  }
  if (!records.length) return null;
  const pool = records.some(isLive) ? records.filter(isLive) : records;
  const best = pool.reduce((a, b) => (b.modal_price > a.modal_price ? b : a));
  return {
    commodity: crop,
    price: best.modal_price,
    market: best.market,
    district: best.district,
    live: isLive(best),
  };
}

async function fetchRates(state, district) {
  const rows = await Promise.all(STAPLES.map((crop) => bestFor(crop, state, district)));
  return rows.filter(Boolean);
}

export default function useTodayRates(state, district = null) {
  const [rows, setRows] = useState(() => readCache(state, district));

  useEffect(() => {
    const cached = readCache(state, district);
    if (cached) {
      setRows(cached);
      return undefined;
    }
    let active = true;
    setRows(null);
    fetchRates(state, district)
      .then((fetched) => {
        if (!active) return;
        setRows(fetched);
        if (fetched.length) writeCache(state, district, fetched);
      })
      .catch(() => active && setRows([]));
    return () => {
      active = false;
    };
  }, [state, district]);

  return rows;
}
