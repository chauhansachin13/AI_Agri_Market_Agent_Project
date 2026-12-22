import axios from 'axios';

import { config } from '../config/index.js';

let cached = { url: null, instance: null };

// When the AI service was last asked anything, and last woken: see wakeIfIdle.
let lastCallAt = 0;
let lastWakeAt = 0;
let wakeFailureLogged = false;

/**
 * The axios instance, rebuilt if the target URL changes.
 *
 * Resolving lazily rather than at import time means the service address can be
 * set after this module is loaded — which is what the test harness does, and
 * what a late-loading secrets provider would do in deployment.
 */
/**
 * Some platforms expose a linked service as a bare `host:port` with no scheme —
 * Render's `fromService` is one. Axios treats that as a relative URL and every
 * call fails confusingly, so the scheme is filled in here: localhost over http,
 * anything else over https.
 */
function normaliseServiceUrl(value) {
  if (!value) return value;
  if (/^https?:\/\//i.test(value)) return value;
  const local = /^(localhost|127\.0\.0\.1|\[::1\])(:|$)/i.test(value);
  return `${local ? 'http' : 'https'}://${value}`;
}

function instance() {
  const url = normaliseServiceUrl(process.env.AI_SERVICE_URL || config.aiServiceUrl);
  if (cached.url !== url) {
    cached = {
      url,
      instance: axios.create({
        baseURL: url,
        timeout: config.aiServiceTimeoutMs,
        headers: { 'Content-Type': 'application/json' },
      }),
    };
  }
  return cached.instance;
}

/** The instance for a real request, which also counts as the service being in use. */
function client() {
  lastCallAt = Date.now();
  return instance();
}

/** A readable message from a FastAPI error body, whatever its shape. */
function describeDetail(detail) {
  if (Array.isArray(detail)) {
    // Validation errors arrive as [{ loc, msg, type }, ...].
    return detail
      .map((item) => (item?.loc ? `${item.loc.slice(1).join('.')}: ${item.msg}` : String(item)))
      .join('; ');
  }
  if (detail && typeof detail === 'object') return JSON.stringify(detail);
  return detail;
}

function wrapError(error, action) {
  const status = error.response?.status;
  const detail = describeDetail(error.response?.data?.detail) || error.message;
  const wrapped = new Error(`AI service ${action} failed: ${detail}`);
  // A timeout or a downed AI service is a gateway problem, not the client's.
  wrapped.statusCode = status && status < 500 ? status : 502;
  return wrapped;
}

/** Run the full multi-agent pipeline over a farmer query. */
export async function runAgentQuery(payload) {
  try {
    const { data } = await client().post('/agent/query', payload);
    return data;
  } catch (error) {
    throw wrapError(error, 'query');
  }
}

/** Parse a query through the NLP pipeline without running the agents. */
export async function parseQuery(payload) {
  try {
    const { data } = await client().post('/nlp/parse', payload);
    return data;
  } catch (error) {
    throw wrapError(error, 'parse');
  }
}

export async function fetchMandiPrices(params) {
  try {
    const { data } = await client().get('/mandi/prices', { params });
    return data;
  } catch (error) {
    throw wrapError(error, 'price lookup');
  }
}

export async function fetchBuyers(params) {
  try {
    const { data } = await client().get('/mandi/buyers', { params });
    return data;
  } catch (error) {
    throw wrapError(error, 'buyer lookup');
  }
}

export async function fetchTrend(params) {
  try {
    const { data } = await client().get('/mandi/trend', { params });
    return data;
  } catch (error) {
    throw wrapError(error, 'trend lookup');
  }
}

export async function fetchSeries(params) {
  try {
    const { data } = await client().get('/mandi/series', { params });
    return data;
  } catch (error) {
    throw wrapError(error, 'series lookup');
  }
}

export async function health() {
  try {
    const { data } = await client().get('/health', { timeout: 5000 });
    return { reachable: true, ...data };
  } catch (error) {
    return { reachable: false, error: error.message };
  }
}

// An idle AI service may have been stopped, and its first request then waits
// for it to start. Waking it as a visitor arrives starts that wait before
// their first question instead of during it.
const WAKE_IDLE_MS = 4 * 60 * 1000;
const WAKE_GAP_MS = 60 * 1000;

/**
 * Ask the AI service for its language list, the cheapest thing it serves.
 * The returned promise never rejects, so callers do not await it: a failure
 * is logged once, then not again until a wake succeeds. /health is not used
 * because it builds the knowledge-base index.
 */
export function wakeAiService(now = Date.now()) {
  lastWakeAt = now;
  return instance()
    .get('/languages')
    .then(() => {
      lastCallAt = Date.now();
      wakeFailureLogged = false;
    })
    .catch((error) => {
      if (wakeFailureLogged) return;
      wakeFailureLogged = true;
      console.warn(`[ai] could not wake the AI service: ${error.message}`);
    });
}

/**
 * Wake the AI service if nothing has asked it anything for about 4 minutes,
 * at most once a minute. Returns the wake request when one is sent, else null.
 */
export function wakeIfIdle(now = Date.now()) {
  if (now - lastCallAt < WAKE_IDLE_MS || now - lastWakeAt < WAKE_GAP_MS) return null;
  return wakeAiService(now);
}

/** Test hook: forget every call and wake so far. */
export function resetWakeState() {
  lastCallAt = 0;
  lastWakeAt = 0;
  wakeFailureLogged = false;
}

export { normaliseServiceUrl };

export async function fetchForecast(params) {
  try {
    const { data } = await client().get('/mandi/forecast', { params });
    return data;
  } catch (error) {
    throw wrapError(error, 'forecast');
  }
}

export async function fetchWeather(params) {
  try {
    const { data } = await client().get('/weather/outlook', { params });
    return data;
  } catch (error) {
    throw wrapError(error, 'weather lookup');
  }
}

export async function fetchLanguages() {
  try {
    const { data } = await client().get('/languages');
    return data;
  } catch (error) {
    throw wrapError(error, 'language lookup');
  }
}

export async function fetchCatalog() {
  try {
    const { data } = await client().get('/catalog');
    return data;
  } catch (error) {
    throw wrapError(error, 'catalog lookup');
  }
}
