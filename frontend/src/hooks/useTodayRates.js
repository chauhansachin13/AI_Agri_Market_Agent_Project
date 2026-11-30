import { useEffect, useState } from 'react';

import * as api from '../services/api.js';

/**
 * Today's best mandi rate for a few staple crops in a state. Real figures
 * only: `null` while loading, `[]` when nothing could be fetched (so nothing
 * is shown, never an invented rate), and each row says whether it is live.
 */
export const STAPLES = ['Onion', 'Potato', 'Tomato', 'Wheat', 'Paddy(Dhan)(Common)', 'Maize'];

const CACHE_KEY = 'agri.todayRates';
const CACHE_MS = 10 * 60 * 1000;

function readCache(state) {
  try {
    const cached = JSON.parse(sessionStorage.getItem(CACHE_KEY) || 'null');
    if (cached && cached.state === state && Date.now() - cached.at < CACHE_MS) return cached.rows;
  } catch {
    /* no storage: fetch again */
  }
  return null;
}

function writeCache(state, rows) {
  try {
    sessionStorage.setItem(CACHE_KEY, JSON.stringify({ state, at: Date.now(), rows }));
  } catch {
    /* the next visit simply fetches again */
  }
}

async function fetchRates(state) {
  const settled = await Promise.allSettled(
    STAPLES.map((crop) => api.mandiPrices({ crop, state, limit: 12 })),
  );
  return settled.flatMap((result, index) => {
    const records = result.status === 'fulfilled' ? result.value?.records || [] : [];
    if (!records.length) return [];
    const best = records.reduce((a, b) => (b.modal_price > a.modal_price ? b : a));
    return [{
      commodity: STAPLES[index],
      price: best.modal_price,
      market: best.market,
      district: best.district,
      live: best.source === 'agmarknet',
    }];
  });
}

export default function useTodayRates(state) {
  const [rows, setRows] = useState(() => readCache(state));

  useEffect(() => {
    const cached = readCache(state);
    if (cached) {
      setRows(cached);
      return undefined;
    }
    let active = true;
    setRows(null);
    fetchRates(state)
      .then((fetched) => {
        if (!active) return;
        setRows(fetched);
        if (fetched.length) writeCache(state, fetched);
      })
      .catch(() => active && setRows([]));
    return () => {
      active = false;
    };
  }, [state]);

  return rows;
}
