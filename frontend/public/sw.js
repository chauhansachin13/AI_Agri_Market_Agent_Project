/**
 * Service worker.
 *
 * Rural connectivity is the constraint this exists for: the report's own
 * motivation is farmers on intermittent, low-bandwidth links. Two strategies,
 * chosen by what breaks if the data is stale:
 *
 *   - App shell and hashed assets: cache-first. They are immutable (the
 *     filename changes when the content does), so serving from cache is always
 *     correct and makes a repeat visit instant and offline-capable. A page
 *     opened from the network that is slow (3 s) or fails gets the kept shell,
 *     which is always kept together with the files it loads.
 *
 *   - API responses: network-first, falling back to the last good response
 *     when the network is slow (6 s), down, or answers with a server error.
 *     A price must be fresh when the network allows. When it does not, a
 *     yesterday's price clearly labelled as stale beats a blank screen — the
 *     client marks these with the `X-From-Cache` header so the UI can say so.
 *
 * Prices are never *written* from cache into a decision silently: the header
 * is what lets the interface tell the farmer the figure may be old.
 */

// The build writes its own id here (see vite.config.js), so each deploy starts
// a fresh shell cache. A dev server serves this file as it is.
const BUILD_ID = 'dev';
const SHELL_CACHE = `agri-shell-${BUILD_ID}`;
// API copies do not depend on the build, so they outlive a deploy: a farmer
// offline just after an update still has the last prices. Change the name
// only when a kept response changes shape.
const DATA_CACHE = 'agri-data-v3';

const SHELL_ASSETS = ['/', '/manifest.webmanifest', '/icon.svg'];

// Marks the last build's shell cache, which is kept until the next deploy
// (see activate).
const RETIRED = '/sw-retired';

// How long a page or an API answer may take before the kept copy is shown.
const SHELL_WAIT_MS = 3000;
const API_WAIT_MS = 6000;

// Every file of the current build, listed by the build itself. Routes are
// split into their own chunks, so caching only the shell left any page not yet
// opened online without its code — offline, it rendered blank.
async function buildAssets() {
  try {
    const response = await fetch('/precache-manifest.json', { cache: 'no-store' });
    if (!response.ok) return [];
    const files = await response.json();
    return files.map((file) => `/${file}`);
  } catch {
    return []; // no manifest (a dev server): the shell alone is still useful
  }
}

// Endpoints worth keeping a copy of. Auth and mutations are excluded: a stale
// login or a replayed listing would be wrong, not merely old.
// The catalog is kept too, so the crop and district pickers keep every option
// offline instead of falling back to a short built-in list.
const CACHEABLE_API = [
  /^\/api\/mandis/,
  /^\/api\/prices/,
  /^\/api\/queries\/languages/,
  /^\/api\/catalog/,
];

// The files a page loads, as the build writes them into index.html.
const PAGE_FILES = /(?:src|href)="(\/assets\/[^"]+)"/g;
const filesOf = (html) => [...html.matchAll(PAGE_FILES)].map(([, file]) => file);

/**
 * True for a file the server has. Asked for one it does not have (an older or
 * newer build's), the server answers with the app's page, its fallback for
 * client-side routes. Kept under the file's name, that page would stand in for
 * the file for as long as this build is in use.
 */
function isFile(response) {
  return response.ok && !(response.headers.get('Content-Type') || '').includes('text/html');
}

async function keepFile(cache, url) {
  const response = await fetch(url);
  if (!isFile(response)) throw new TypeError(`${url} is not a file of this build`);
  await cache.put(url, response);
}

// The other pages' code, fetched only when the page asks: after it has
// loaded and gone idle, and not on a 2G or data-saver link (src/serviceWorker.js).
// Fetching it at install competed with the first visit for a slow link.
// Files already kept are skipped, so a repeat visit costs one small request.
let precaching = null;
function precacheBuild() {
  if (!precaching) {
    precaching = (async () => {
      const cache = await caches.open(SHELL_CACHE);
      // One at a time, so the farmer's own requests are never queued behind them.
      for (const url of await buildAssets()) {
        if (!(await cache.match(url, MATCH))) await keepFile(cache, url).catch(() => {});
      }
    })().finally(() => {
      precaching = null;
    });
  }
  return precaching;
}

// The shell is kept with the files it loads: without them the kept page opens
// blank offline, and on 2G or data saver the page never asks for the rest. The
// visit that registered this worker has just loaded them, so the browser
// usually has them already. If one cannot be kept, this worker is not
// installed: the current one stays, and the browser tries again later.
self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(SHELL_CACHE);
      await cache.addAll(SHELL_ASSETS);
      const page = await (await cache.match('/', MATCH)).text();
      await Promise.all(filesOf(page).map((file) => keepFile(cache, file)));
      await self.skipWaiting();
    })(),
  );
});

// True the first time a shell cache is seen here: it belongs to the build this
// worker replaces, and is marked and kept. One already marked is older.
async function retire(key) {
  const cache = await caches.open(key);
  if (await cache.match(RETIRED)) return false;
  await cache.put(RETIRED, new Response(''));
  return true;
}

// The last build's shell cache stays until the next deploy, because a tab
// still running that build loads its other pages' code from it. Older ones go.
self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) {
        if (key === SHELL_CACHE || key === DATA_CACHE) continue;
        if (key.startsWith('agri-shell-') && (await retire(key))) continue;
        await caches.delete(key);
      }
      await self.clients.claim();
    })(),
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'precache') event.waitUntil(precacheBuild());
});

function isCacheableApi(pathname) {
  return CACHEABLE_API.some((pattern) => pattern.test(pathname));
}

/**
 * The network's answer, unless it takes longer than `wait` or fails (no
 * answer, or a server error): then the kept copy, if there is one. Without a
 * copy, the network's answer however late or bad, as if there were no worker.
 */
function networkOrCopy(network, wait, copy) {
  return new Promise((resolve, reject) => {
    let settled = false;
    let timer;
    const settle = (finish, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      finish(value);
    };
    // Resolves true once a copy has been served.
    const tryCopy = () =>
      copy().then(
        (kept) => {
          if (kept) settle(resolve, kept);
          return Boolean(kept);
        },
        () => false,
      );
    timer = setTimeout(tryCopy, wait);
    network.then(
      (response) => {
        if (settled) return;
        if (response.status >= 500) tryCopy().then((served) => served || settle(resolve, response));
        else settle(resolve, response);
      },
      (error) => {
        if (settled) return;
        tryCopy().then((served) => served || settle(reject, error));
      },
    );
  });
}

async function lastGoodCopy(request) {
  const cache = await caches.open(DATA_CACHE);
  const cached = await cache.match(request, MATCH);
  if (!cached) return undefined;
  // Tell the app the figures are from cache so it can label them.
  const headers = new Headers(cached.headers);
  headers.set('X-From-Cache', 'true');
  return new Response(await cached.blob(), {
    status: cached.status,
    statusText: cached.statusText,
    headers,
  });
}

// Every good answer is kept, including one that arrives after the copy was
// shown, so the next slow visit shows the newest figures.
async function keepCopy(request, arriving) {
  try {
    const response = await arriving;
    // no-store marks a partial answer (some crops missing or late): keeping it
    // would replace a complete copy.
    const partial = /no-store/i.test(response.headers.get('Cache-Control') || '');
    if (response.ok && !partial) await (await caches.open(DATA_CACHE)).put(request, response);
  } catch {
    /* nothing new to keep */
  }
}

function networkFirst(event) {
  const { request } = event;
  const network = fetch(request);
  // Copied before the page starts reading the body.
  event.waitUntil(keepCopy(request, network.then((response) => response.clone())));
  return networkOrCopy(network, API_WAIT_MS, () => lastGoodCopy(request));
}

/**
 * A page that arrives replaces the kept shell, even when the kept one was
 * shown because this one was slow, but only if every file it loads is kept
 * too. A newer build's page points at files this cache does not have and
 * would open blank offline; that build's own worker keeps it at install.
 */
async function keepShell(arriving) {
  try {
    const response = await arriving;
    const type = response.headers.get('Content-Type') || '';
    if (!response.ok || response.redirected || !type.includes('text/html')) return;
    const html = await response.text();
    const cache = await caches.open(SHELL_CACHE);
    for (const file of filesOf(html)) {
      if (!(await cache.match(file, MATCH))) return;
    }
    await cache.put('/', new Response(html, { headers: { 'Content-Type': type } }));
  } catch {
    /* no page: the kept one stays */
  }
}

function navigation(event) {
  const network = fetch(event.request);
  event.waitUntil(keepShell(network.then((response) => response.clone())));
  // This build's shell: the last build's cache has one too.
  const shell = () => caches.open(SHELL_CACHE).then((cache) => cache.match('/', MATCH));
  return networkOrCopy(network, SHELL_WAIT_MS, shell);
}

// Vary is ignored when serving the shell and hashed assets: the gateway's
// CORS layer marks every response `Vary: Origin`, files precached at install
// were stored without an Origin header, and module scripts are requested with
// one — so without this every precached route chunk missed the cache, went to
// the network and, offline, failed to load. A hashed file has one content
// whatever the request headers, which is what makes ignoring Vary safe.
const MATCH = { ignoreVary: true };

async function cacheFirst(request) {
  const cache = await caches.open(SHELL_CACHE);
  // This build's files, else the last build's, which a tab still running
  // that build asks for. A page an older worker kept under a file's name is
  // passed over.
  const cached = (await cache.match(request, MATCH)) || (await caches.match(request, MATCH));
  if (cached && isFile(cached)) return cached;

  const response = await fetch(request);
  if (isFile(response) && new URL(request.url).origin === self.location.origin) {
    cache.put(request, response.clone());
  }
  return response;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname.startsWith('/api/')) {
    if (isCacheableApi(url.pathname)) event.respondWith(networkFirst(event));
    return;
  }

  // Client-side routes have no file of their own; they are the app shell.
  if (request.mode === 'navigate') {
    event.respondWith(navigation(event));
    return;
  }

  event.respondWith(cacheFirst(request));
});
