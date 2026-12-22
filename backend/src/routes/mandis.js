import { Router } from 'express';

import { asyncRoute } from '../middleware/errorHandler.js';
import { cacheStats, priceTtl, withCache } from '../services/mandiCache.js';
import { fetchBuyers, fetchMandiPrices } from '../services/aiClient.js';

export const mandisRouter = Router();

/** Cached mandi price records for the dashboard. */
mandisRouter.get(
  '/',
  asyncRoute(async (req, res) => {
    const params = {
      crop: req.query.crop,
      state: req.query.state,
      district: req.query.district,
      limit: Math.min(Number.parseInt(req.query.limit, 10) || 50, 200),
    };

    const { value, cached } = await withCache('prices', params, () => fetchMandiPrices(params), {
      ttlMs: priceTtl,
    });
    res.set('X-Cache', cached ? 'HIT' : 'MISS');
    res.json({ cached, count: value.length, records: value });
  }),
);

/** The home screen's crops, in its order. */
const TODAY_CROPS = ['Onion', 'Potato', 'Tomato', 'Wheat', 'Paddy(Dhan)(Common)', 'Maize'];
const MAX_TODAY_CROPS = 12;

// The website gives up on a request after 40 s (frontend/src/services/api.js),
// and one crop can need two AI lookups in a row, each allowed
// AI_SERVICE_TIMEOUT_MS (38 s in production). So /today answers by this
// deadline with the crops that are ready; the rest go on loading into the
// cache for the next visit.
const TODAY_DEADLINE_MS = 30 * 1000;
let todayDeadlineMs = TODAY_DEADLINE_MS;

// A crop whose lookups failed or were not done by the deadline.
const MISSING = { row: null, complete: false };

const isLive = (record) => record.source === 'agmarknet';
const trimmed = (value) => (typeof value === 'string' && value.trim() ? value.trim() : null);

/**
 * One crop's records for a place, from the same cache entry that
 * GET /api/mandis uses for limit=12, or null when the lookup failed.
 * `usage.lookups` counts the AI service calls the request had to make.
 */
async function todayRecords(crop, state, district, usage) {
  const params = { crop, state, district, limit: 12 };
  try {
    const { value } = await withCache(
      'prices',
      params,
      () => {
        usage.lookups += 1;
        return fetchMandiPrices(params);
      },
      { ttlMs: priceTtl },
    );
    return Array.isArray(value) ? value : [];
  } catch {
    return null;
  }
}

/**
 * The best rate for one crop, chosen as the home screen chose it in the
 * browser: the district's mandis first. When none of them is live today, the
 * state's best live price is worth more than reference data for the district.
 * A failed lookup counts as no records, but leaves the answer incomplete:
 * a working AI service might have given a different row.
 */
async function bestToday(crop, state, district, usage) {
  let complete = true;
  const lookup = async (place) => {
    const records = await todayRecords(crop, state, place, usage);
    if (records === null) complete = false;
    return records ?? [];
  };

  let records = district ? await lookup(district) : [];
  if (!records.some(isLive)) {
    const statewide = await lookup(undefined);
    if (statewide.some(isLive) || !records.length) records = statewide;
  }
  if (!records.length) return { row: null, complete };
  const pool = records.some(isLive) ? records.filter(isLive) : records;
  const best = pool.reduce((a, b) => (b.modal_price > a.modal_price ? b : a));
  return {
    row: {
      commodity: crop,
      price: best.modal_price,
      market: best.market,
      district: best.district,
      live: isLive(best),
    },
    complete,
  };
}

/** Each promise's value, or `fallback` for any still pending after `ms`. */
async function settleBy(promises, ms, fallback) {
  let timer;
  const late = new Promise((resolve) => {
    timer = setTimeout(resolve, ms, fallback);
  });
  try {
    return await Promise.all(promises.map((promise) => Promise.race([promise, late])));
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Today's rates for the home screen in one request, where the page used to
 * make up to two per crop. The crops are looked up in parallel; one that
 * fails, has no data or is not ready by the deadline is left out, so the rest
 * still show.
 *
 * Only a complete answer may be kept by the browser. One missing a crop that
 * failed or was late is sent with no-store, so the next visit asks again. With
 * nothing to show because lookups failed or were late, the answer is a 502:
 * the service worker then shows its last good copy instead of replacing it
 * with nothing.
 */
mandisRouter.get(
  '/today',
  asyncRoute(async (req, res) => {
    const state = trimmed(req.query.state);
    if (!state) return res.status(400).json({ error: 'state is required' });
    const district = trimmed(req.query.district);

    // Every entry that is not empty is a crop, a repeated one too.
    const asked = req.query.crops === undefined ? [] : String(req.query.crops).split(',');
    const named = asked.map((crop) => crop.trim()).filter(Boolean);
    if (named.length > MAX_TODAY_CROPS) {
      return res
        .status(400)
        .json({ error: `At most ${MAX_TODAY_CROPS} crops can be asked for at once` });
    }
    const crops = named.length ? named : TODAY_CROPS;

    const usage = { lookups: 0 };
    const results = await settleBy(
      crops.map((crop) => bestToday(crop, state, district, usage).catch(() => MISSING)),
      todayDeadlineMs,
      MISSING,
    );
    // Read by the /today request budget in app.js.
    res.locals.priceLookups = usage.lookups;

    const rows = results.map((result) => result.row).filter(Boolean);
    if (results.every((result) => result.complete)) {
      res.set('Cache-Control', 'private, max-age=300');
    } else {
      res.set('Cache-Control', 'no-store');
      if (!rows.length) {
        return res.status(502).json({ error: "Today's rates could not be fetched" });
      }
    }
    return res.json({ state, district, rows });
  }),
);

/** Test hook: how long /today waits for lookups; no argument restores the default. */
export function setTodayDeadline(ms = TODAY_DEADLINE_MS) {
  todayDeadlineMs = ms;
}

/** APMC and buyer contacts, serving the buyer_search intent. */
mandisRouter.get(
  '/buyers',
  asyncRoute(async (req, res) => {
    const params = {
      state: req.query.state,
      district: req.query.district,
      crop: req.query.crop,
    };

    const { value, cached } = await withCache('buyers', params, () => fetchBuyers(params));
    res.set('X-Cache', cached ? 'HIT' : 'MISS');
    res.json({ cached, count: value.length, buyers: value });
  }),
);

mandisRouter.get('/cache-stats', (_req, res) => {
  res.json(cacheStats());
});
