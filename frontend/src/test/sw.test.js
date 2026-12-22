// @vitest-environment node
import fs from 'node:fs';

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

/**
 * public/sw.js run as a browser would run it: its own scope, an in-memory
 * Cache Storage, and a network each test scripts, on fake timers so "slow"
 * is exact.
 */
const SOURCE = fs.readFileSync(new URL('../../public/sw.js', import.meta.url), 'utf8');
const ORIGIN = 'https://agri.test';
const href = (url) => new URL(url, ORIGIN).href;

class FakeCache {
  constructor(fetch) {
    this.fetch = fetch;
    this.entries = new Map();
  }

  async match(request) {
    const kept = this.entries.get(href(request.url || request));
    return kept ? kept.clone() : undefined;
  }

  async put(request, response) {
    this.entries.set(href(request.url || request), response);
  }

  async add(request) {
    const response = await this.fetch(request);
    if (!response.ok) throw new TypeError('bad response');
    await this.put(request, response);
  }

  async addAll(requests) {
    for (const request of requests) await this.add(request);
  }

  async text(url) {
    const kept = await this.match(url);
    return kept ? kept.text() : undefined;
  }
}

class FakeCacheStorage {
  constructor(fetch) {
    this.fetch = fetch;
    this.stores = new Map();
  }

  async open(name) {
    if (!this.stores.has(name)) this.stores.set(name, new FakeCache(this.fetch));
    return this.stores.get(name);
  }

  async match(request) {
    for (const cache of this.stores.values()) {
      const kept = await cache.match(request);
      if (kept) return kept;
    }
    return undefined;
  }

  async keys() {
    return [...this.stores.keys()];
  }

  async delete(name) {
    return this.stores.delete(name);
  }
}

// The network: each test answers by path; anything unscripted is offline.
let routes;
// `caches` is the storage an earlier build's worker left, for a deploy.
function startWorker({ buildId, caches: left } = {}) {
  const handlers = {};
  const fetch = vi.fn((input, init) => {
    const url = new URL(input.url || input, ORIGIN);
    const answer = routes[url.pathname];
    return answer ? answer(init) : Promise.reject(new TypeError('Failed to fetch'));
  });
  const caches = left || new FakeCacheStorage(fetch);
  const self = {
    location: { origin: ORIGIN },
    addEventListener: (type, handler) => {
      handlers[type] = handler;
    },
    skipWaiting: vi.fn(() => Promise.resolve()),
    clients: { claim: vi.fn(() => Promise.resolve()) },
  };
  const source = buildId
    ? SOURCE.replace(/const BUILD_ID = '[^']*';/, `const BUILD_ID = '${buildId}';`)
    : SOURCE;
  // Timers go through these so the test's fake clock drives them.
  new Function('self', 'caches', 'fetch', 'setTimeout', 'clearTimeout', source)(
    self,
    caches,
    fetch,
    (callback, ms) => setTimeout(callback, ms),
    (id) => clearTimeout(id),
  );

  const extendable = (extra) => {
    const waits = [];
    return { event: { ...extra, waitUntil: (promise) => waits.push(promise) }, waits };
  };
  return {
    caches,
    fetch,
    self,
    shell: () => caches.open(`agri-shell-${buildId || 'dev'}`),
    data: () => caches.open('agri-data-v3'),
    async install() {
      const { event, waits } = extendable({});
      handlers.install(event);
      await Promise.all(waits);
    },
    async activate() {
      const { event, waits } = extendable({});
      handlers.activate(event);
      await Promise.all(waits);
    },
    async message(data) {
      const { event, waits } = extendable({ data });
      handlers.message(event);
      await Promise.all(waits);
    },
    // A fetch event: what the page gets (null if the worker left it alone),
    // and a promise for the work it carries on with afterwards.
    request(url, { mode = 'cors', method = 'GET' } = {}) {
      let response = null;
      const { event, waits } = extendable({
        request: { url: href(url), method, mode, headers: new Headers() },
        respondWith: (promise) => {
          response = Promise.resolve(promise);
        },
      });
      handlers.fetch(event);
      return { response, settled: () => Promise.allSettled(waits) };
    },
  };
}

const page = (body) =>
  new Response(body, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
const json = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
const after = (ms, make) => () => new Promise((resolve) => setTimeout(() => resolve(make()), ms));
const now = (make) => () => Promise.resolve(make());

// Whether a promise has settled yet, without waiting for it.
function watch(promise) {
  const state = { settled: false };
  promise.then(
    () => (state.settled = true),
    () => (state.settled = true),
  );
  return state;
}

const SHELL_HTML =
  '<script type="module" src="/assets/index-old.js"></script><link rel="stylesheet" href="/assets/index-old.css">';
const TODAY = '/api/mandis/today?state=Telangana&district=Warangal';
const script = (body) => new Response(body, { headers: { 'Content-Type': 'text/javascript' } });

beforeEach(() => {
  vi.useFakeTimers();
  routes = {
    '/': now(() => page(SHELL_HTML)),
    '/manifest.webmanifest': now(() => json({ name: 'Agri' })),
    '/icon.svg': now(() => new Response('<svg/>')),
    '/assets/index-old.js': now(() => script('old')),
    '/assets/index-old.css': now(() => new Response('body{}', { headers: { 'Content-Type': 'text/css' } })),
  };
});

afterEach(() => {
  vi.useRealTimers();
});

describe('installing', () => {
  it("keeps the shell and the files it loads, not the other pages' code", async () => {
    routes['/precache-manifest.json'] = now(() => json(['assets/index-old.js', 'assets/Dashboard.js']));
    const worker = startWorker({ buildId: 'b1' });
    await worker.install();
    expect(worker.fetch.mock.calls.map(([url]) => url)).toEqual([
      '/',
      '/manifest.webmanifest',
      '/icon.svg',
      '/assets/index-old.js',
      '/assets/index-old.css',
    ]);
    expect(await worker.caches.keys()).toEqual(['agri-shell-b1']);
    expect(worker.self.skipWaiting).toHaveBeenCalled();
  });

  it('so the shell opens offline where the page never asks for the rest (2G, data saver)', async () => {
    const worker = startWorker();
    await worker.install();
    await worker.activate();
    routes = {}; // offline
    expect(await (await worker.request('/', { mode: 'navigate' }).response).text()).toBe(SHELL_HTML);
    expect(await (await worker.request('/assets/index-old.js').response).text()).toBe('old');
    expect(await (await worker.request('/assets/index-old.css').response).text()).toBe('body{}');
  });

  it('is refused when a file of the page cannot be kept, so the current worker stays', async () => {
    // The server's answer for a file it does not have is the app's page.
    routes['/assets/index-old.css'] = now(() => page('<!doctype html>'));
    const fallback = startWorker();
    await expect(fallback.install()).rejects.toThrow('/assets/index-old.css');
    expect(fallback.self.skipWaiting).not.toHaveBeenCalled();

    delete routes['/assets/index-old.css'];
    const offline = startWorker();
    await expect(offline.install()).rejects.toThrow('Failed to fetch');
    expect(offline.self.skipWaiting).not.toHaveBeenCalled();
  });

  it('names its shell cache after the build, and a dev server serves it unstamped', async () => {
    expect(SOURCE.match(/const BUILD_ID = '[^']*';/g)).toEqual(["const BUILD_ID = 'dev';"]);
    const worker = startWorker();
    await worker.install();
    expect(await worker.caches.keys()).toEqual(['agri-shell-dev']);
  });
});

describe('activating', () => {
  it("keeps the last build's files until the next deploy, and the API copies always", async () => {
    const first = startWorker({ buildId: 'b2' });
    for (const name of ['agri-shell-v3', 'agri-data-v2', 'agri-data-v3', 'agri-shell-b2']) {
      await first.caches.open(name);
    }
    await first.activate();
    // agri-shell-v3 is the build this worker replaced.
    expect(await first.caches.keys()).toEqual(['agri-shell-v3', 'agri-data-v3', 'agri-shell-b2']);
    expect(first.self.clients.claim).toHaveBeenCalled();

    const next = startWorker({ buildId: 'b3', caches: first.caches });
    await next.caches.open('agri-shell-b3');
    await next.activate();
    expect(await next.caches.keys()).toEqual(['agri-data-v3', 'agri-shell-b2', 'agri-shell-b3']);
  });

  it('lets a tab still running the last build open a page it had not opened', async () => {
    const last = startWorker({ buildId: 'b1' });
    await last.install();
    await (await last.shell()).put('/assets/Dashboard-b1.js', script('dashboard b1'));

    // Deploy: the server now has only the next build, and answers the page
    // for the last build's files.
    routes['/'] = now(() => page('<script type="module" src="/assets/index-b2.js"></script>'));
    routes['/assets/index-b2.js'] = now(() => script('b2'));
    routes['/assets/Dashboard-b1.js'] = now(() => page('<!doctype html>'));
    const next = startWorker({ buildId: 'b2', caches: last.caches });
    await next.install();
    await next.activate();

    expect(await (await next.request('/assets/Dashboard-b1.js').response).text()).toBe('dashboard b1');
  });
});

describe("the other pages' code", () => {
  beforeEach(() => {
    routes['/precache-manifest.json'] = vi.fn(now(() => json(['assets/a.js', 'assets/b.js', 'assets/c.css'])));
    for (const file of ['/assets/a.js', '/assets/b.js', '/assets/c.css']) {
      routes[file] = now(() => new Response(`/* ${file} */`));
    }
  });

  it('is fetched when the page asks, skipping files already kept', async () => {
    const worker = startWorker();
    await (await worker.shell()).put('/assets/a.js', new Response('kept'));
    await worker.message({ type: 'precache' });

    expect(routes['/precache-manifest.json']).toHaveBeenCalledWith({ cache: 'no-store' });
    const fetched = worker.fetch.mock.calls.map(([url]) => url);
    expect(fetched).toEqual(['/precache-manifest.json', '/assets/b.js', '/assets/c.css']);
    const shell = await worker.shell();
    expect(await shell.text('/assets/a.js')).toBe('kept');
    expect(await shell.text('/assets/c.css')).toBe('/* /assets/c.css */');
  });

  it('is fetched once when two tabs ask at the same time', async () => {
    const worker = startWorker();
    await Promise.all([worker.message({ type: 'precache' }), worker.message({ type: 'precache' })]);
    const fetched = worker.fetch.mock.calls.map(([url]) => url);
    expect(fetched.filter((url) => url === '/assets/b.js')).toHaveLength(1);
  });

  it('is not fetched for any other message', async () => {
    const worker = startWorker();
    await worker.message({ type: 'something-else' });
    expect(worker.fetch).not.toHaveBeenCalled();
  });

  it("skips a file the server answers with the app's page", async () => {
    routes['/assets/b.js'] = now(() => page('<!doctype html>'));
    const worker = startWorker();
    await worker.message({ type: 'precache' });
    const shell = await worker.shell();
    expect(await shell.text('/assets/b.js')).toBeUndefined();
    expect(await shell.text('/assets/c.css')).toBe('/* /assets/c.css */');
  });
});

describe('opening a page', () => {
  async function withKeptShell() {
    const worker = startWorker();
    await worker.install(); // keeps SHELL_HTML as '/', with its files
    worker.fetch.mockClear();
    return worker;
  }

  const open = (worker, path = '/dashboard') => worker.request(path, { mode: 'navigate' });

  it('shows the page from the network when it comes in time', async () => {
    const worker = await withKeptShell();
    routes['/dashboard'] = after(2000, () => page('fresh'));
    const { response } = open(worker);
    await vi.advanceTimersByTimeAsync(2000);
    expect(await (await response).text()).toBe('fresh');
  });

  it('shows the kept shell when the network takes longer than 3 s', async () => {
    const worker = await withKeptShell();
    routes['/dashboard'] = after(10000, () => page(SHELL_HTML));
    const { response } = open(worker);
    const state = watch(response);
    await vi.advanceTimersByTimeAsync(2999);
    expect(state.settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(await (await response).text()).toBe(SHELL_HTML);
  });

  it('keeps the slow page when it arrives, if every file it loads is kept', async () => {
    const worker = await withKeptShell();
    const fresh = `${SHELL_HTML}<!-- fresh -->`;
    routes['/dashboard'] = after(10000, () => page(fresh));
    const { response, settled } = open(worker);
    await vi.advanceTimersByTimeAsync(3000);
    expect(await (await response).text()).toBe(SHELL_HTML);
    await vi.advanceTimersByTimeAsync(7000);
    await settled();
    expect(await (await worker.shell()).text('/')).toBe(fresh);
  });

  it("does not keep a newer build's page whose files this cache lacks", async () => {
    const worker = await withKeptShell();
    routes['/dashboard'] = now(() => page('<script type="module" src="/assets/index-new.js"></script>'));
    const { response, settled } = open(worker);
    expect(await (await response).text()).toContain('index-new.js');
    await settled();
    expect(await (await worker.shell()).text('/')).toBe(SHELL_HTML);
  });

  it('does not keep an answer that is not a page', async () => {
    const worker = await withKeptShell();
    routes['/dashboard'] = now(() => json({ not: 'a page' }));
    const { settled } = open(worker);
    await settled();
    expect(await (await worker.shell()).text('/')).toBe(SHELL_HTML);
  });

  it('waits for the network when no shell is kept', async () => {
    const worker = startWorker();
    routes['/dashboard'] = after(10000, () => page('slow but here'));
    const { response } = open(worker);
    const state = watch(response);
    await vi.advanceTimersByTimeAsync(3000);
    expect(state.settled).toBe(false);
    await vi.advanceTimersByTimeAsync(7000);
    expect(await (await response).text()).toBe('slow but here');
  });

  it('shows the kept shell offline, or when the server fails', async () => {
    const offline = await withKeptShell();
    expect(await (await open(offline).response).text()).toBe(SHELL_HTML);

    const failing = await withKeptShell();
    routes['/dashboard'] = now(() => new Response('Bad gateway', { status: 502 }));
    expect(await (await open(failing).response).text()).toBe(SHELL_HTML);
  });

  it("shows this build's shell, not the last build's, after a deploy", async () => {
    routes['/'] = now(() => page('<p>last build</p>'));
    const last = startWorker({ buildId: 'b1' });
    await last.install();
    routes['/'] = now(() => page(SHELL_HTML));
    const next = startWorker({ buildId: 'b2', caches: last.caches });
    await next.install();
    await next.activate();
    // Offline: '/dashboard' is not answered.
    expect(await (await open(next).response).text()).toBe(SHELL_HTML);
  });

  it('fails as the network did when no shell is kept', async () => {
    const worker = startWorker();
    await expect(open(worker).response).rejects.toThrow('Failed to fetch');
    routes['/dashboard'] = now(() => new Response('Unavailable', { status: 503 }));
    expect((await open(worker).response).status).toBe(503);
  });
});

describe('API calls worth keeping', () => {
  async function withCopy(rows = ['yesterday']) {
    const worker = startWorker();
    await (await worker.data()).put(TODAY, json({ rows }));
    return worker;
  }

  const ask = (worker, url = TODAY) => worker.request(url);

  it('answer from the network and keep a copy', async () => {
    const worker = startWorker();
    routes['/api/mandis/today'] = now(() => json({ rows: ['today'] }));
    const { response, settled } = ask(worker);
    const answer = await response;
    expect(await answer.json()).toEqual({ rows: ['today'] });
    expect(answer.headers.get('X-From-Cache')).toBeNull();
    await settled();
    expect(JSON.parse(await (await worker.data()).text(TODAY))).toEqual({ rows: ['today'] });
  });

  it('show the last good copy, marked, when the network takes longer than 6 s', async () => {
    const worker = await withCopy();
    routes['/api/mandis/today'] = after(20000, () => json({ rows: ['today'] }));
    const { response, settled } = ask(worker);
    const state = watch(response);
    await vi.advanceTimersByTimeAsync(5999);
    expect(state.settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    const answer = await response;
    expect(answer.headers.get('X-From-Cache')).toBe('true');
    expect(await answer.json()).toEqual({ rows: ['yesterday'] });

    // The late answer still replaces the copy, for the next visit.
    await vi.advanceTimersByTimeAsync(14000);
    await settled();
    expect(JSON.parse(await (await worker.data()).text(TODAY))).toEqual({ rows: ['today'] });
  });

  it('wait for a slow network when there is no copy', async () => {
    const worker = startWorker();
    routes['/api/mandis/today'] = after(20000, () => json({ rows: ['today'] }));
    const { response } = ask(worker);
    const state = watch(response);
    await vi.advanceTimersByTimeAsync(6000);
    expect(state.settled).toBe(false);
    await vi.advanceTimersByTimeAsync(14000);
    expect(await (await response).json()).toEqual({ rows: ['today'] });
  });

  it('show the copy on a server error, and keep the copy', async () => {
    const worker = await withCopy();
    routes['/api/mandis/today'] = now(() => json({ error: 'down' }, 503));
    const { response, settled } = ask(worker);
    const answer = await response;
    expect(answer.status).toBe(200);
    expect(answer.headers.get('X-From-Cache')).toBe('true');
    expect(await answer.json()).toEqual({ rows: ['yesterday'] });
    await settled();
    expect(JSON.parse(await (await worker.data()).text(TODAY))).toEqual({ rows: ['yesterday'] });
  });

  it('show a partial answer but keep the complete copy', async () => {
    const worker = await withCopy();
    routes['/api/mandis/today'] = now(
      () =>
        new Response(JSON.stringify({ rows: ['part'] }), {
          headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
        }),
    );
    const { response, settled } = ask(worker);
    expect(await (await response).json()).toEqual({ rows: ['part'] });
    await settled();
    expect(JSON.parse(await (await worker.data()).text(TODAY))).toEqual({ rows: ['yesterday'] });
  });

  it('pass a server error through when there is no copy', async () => {
    const worker = startWorker();
    routes['/api/mandis/today'] = now(() => json({ error: 'down' }, 503));
    expect((await ask(worker).response).status).toBe(503);
  });

  it('show the copy offline, and fail as the network did without one', async () => {
    const worker = await withCopy();
    const answer = await ask(worker).response;
    expect(answer.headers.get('X-From-Cache')).toBe('true');

    await expect(ask(startWorker()).response).rejects.toThrow('Failed to fetch');
  });

  it('leave sign-in, other calls and changes alone', async () => {
    const worker = startWorker();
    expect(ask(worker, '/api/auth/me').response).toBeNull();
    expect(ask(worker, '/api/alerts').response).toBeNull();
    expect(worker.request(TODAY, { method: 'POST' }).response).toBeNull();
    expect(worker.fetch).not.toHaveBeenCalled();
  });
});

describe('hashed files', () => {
  it('come from the cache when kept, else from the network and are kept', async () => {
    const worker = startWorker();
    await (await worker.shell()).put('/assets/a.js', new Response('kept'));
    routes['/assets/b.js'] = now(() => new Response('fetched'));

    expect(await (await worker.request('/assets/a.js').response).text()).toBe('kept');
    expect(await (await worker.request('/assets/b.js').response).text()).toBe('fetched');
    expect(await (await worker.shell()).text('/assets/b.js')).toBe('fetched');
  });

  it("pass the app's page on, never kept, when the server has no such file", async () => {
    const worker = startWorker();
    routes['/assets/gone.js'] = now(() => page('<!doctype html>'));
    const answer = await worker.request('/assets/gone.js').response;
    expect(answer.headers.get('Content-Type')).toContain('text/html');
    expect(await (await worker.shell()).text('/assets/gone.js')).toBeUndefined();
  });

  it("pass over a page an older worker kept under a file's name", async () => {
    const worker = startWorker({ buildId: 'b2' });
    await (await worker.caches.open('agri-shell-v3')).put('/assets/shared.js', page('<!doctype html>'));
    routes['/assets/shared.js'] = now(() => script('shared'));
    expect(await (await worker.request('/assets/shared.js').response).text()).toBe('shared');
    expect(await (await worker.shell()).text('/assets/shared.js')).toBe('shared');
  });
});
