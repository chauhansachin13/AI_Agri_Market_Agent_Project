import { useEffect, useState } from 'react';

import * as api from '../services/api.js';

/**
 * Today's best mandi rate for a few staple crops, in the farmer's district
 * first. Real figures only: `null` while loading, `[]` when nothing could be
 * fetched (so nothing is shown, never an invented rate), and each row says
 * whether it is live and which district it is from.
 *
 * The gateway picks the rows (GET /api/mandis/today) from its own cache, in
 * one request: asking for each crop from here took up to a dozen requests,
 * each waiting on the price source.
 */
// The crops the gateway answers for when none are named, in this order.
export const STAPLES = ['Onion', 'Potato', 'Tomato', 'Wheat', 'Paddy(Dhan)(Common)', 'Maize'];

const CACHE_KEY = 'agri.todayRates';
const CACHE_MS = 10 * 60 * 1000;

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

async function fetchRates(state, district) {
  const result = await api.todayRates({ state, district });
  const rows = Array.isArray(result?.rows) ? result.rows : [];
  // The worker's copy from an earlier visit may be days old: never shown as
  // live, and not kept for the tab, so the next visit asks again.
  if (result?.fromCache) return { rows: rows.map((row) => ({ ...row, live: false })), keep: false };
  // A partial answer (some crops missing) is shown, but asked for again next time.
  return { rows, keep: !result?.partial };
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
      .then(({ rows: fetched, keep }) => {
        if (!active) return;
        setRows(fetched);
        if (keep && fetched.length) writeCache(state, district, fetched);
      })
      .catch(() => active && setRows([]));
    return () => {
      active = false;
    };
  }, [state, district]);

  return rows;
}
