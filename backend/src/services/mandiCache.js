/**
 * Mandi price cache (Section 3.5 / 5.1).
 *
 * The report measures two response-time modes: ~1.8 s served from cache and
 * ~4.2 s when the government API is called live. This is that cache — a TTL
 * map keyed by the query parameters, with in-flight request coalescing so a
 * burst of identical queries produces one upstream call rather than many.
 */
import { config } from '../config/index.js';

const entries = new Map(); // key -> { value, expiresAt }
const inFlight = new Map(); // key -> Promise

// An expired entry is only replaced when its key is asked for again, so one
// asked for once (any crop name or place a client sends) would stay for good.
// Expired entries are swept out once per cache lifetime instead.
let nextSweepAt = 0;

function sweepExpired(now) {
  if (now < nextSweepAt) return;
  nextSweepAt = now + config.mandiCacheTtlMs;
  for (const [key, entry] of entries) {
    if (entry.expiresAt <= now) entries.delete(key);
  }
}

const keyOf = (params) =>
  Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([k, v]) => `${k}=${v}`)
    .join('&') || 'all';

// Price answers with no live government record (the AI service's reference
// data, while data.gov.in is unreachable or not yet checked after a restart)
// are kept only briefly, so live prices show soon after the portal answers.
const REFERENCE_PRICE_TTL_MS = 5 * 60 * 1000;

/** How long to keep a price answer: the full lifetime only when it is live. */
export const priceTtl = (records) =>
  Array.isArray(records) && records.some((record) => record?.source === 'agmarknet')
    ? config.mandiCacheTtlMs
    : Math.min(config.mandiCacheTtlMs, REFERENCE_PRICE_TTL_MS);

/**
 * `options.ttlMs` overrides the cache lifetime for this entry: a number, or a
 * function of the loaded value.
 */
export async function withCache(namespace, params, loader, { ttlMs } = {}) {
  const key = `${namespace}:${keyOf(params)}`;
  const now = Date.now();
  sweepExpired(now);

  const cached = entries.get(key);
  if (cached && cached.expiresAt > now) {
    return { value: cached.value, cached: true };
  }

  // Coalesce concurrent misses so N simultaneous requests make one upstream call.
  const pending = inFlight.get(key);
  if (pending) {
    return { value: await pending, cached: false };
  }

  const promise = loader()
    .then((value) => {
      const ttl = typeof ttlMs === 'function' ? ttlMs(value) : (ttlMs ?? config.mandiCacheTtlMs);
      entries.set(key, { value, expiresAt: Date.now() + ttl });
      return value;
    })
    .finally(() => {
      inFlight.delete(key);
    });

  inFlight.set(key, promise);
  return { value: await promise, cached: false };
}

export function invalidateCache() {
  entries.clear();
  nextSweepAt = 0;
}

export function cacheStats() {
  const now = Date.now();
  let live = 0;
  for (const entry of entries.values()) {
    if (entry.expiresAt > now) live += 1;
  }
  return { entries: entries.size, live, ttlMs: config.mandiCacheTtlMs };
}
