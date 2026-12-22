import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';

import { IMAGE, SCRIPT, STYLE, makeDist, removeDist } from './dist-fixture.js';

// Before any module reads the config: a budget small enough to spend here,
// and a build of our own to serve.
process.env.RATE_LIMIT_MAX = '3';
const dist = makeDist();
process.env.FRONTEND_DIST = dist;

const {
  api,
  raw,
  resetStore,
  startStubAiService,
  startTestServer,
  stopStubAiService,
  stopTestServer,
} = await import('./helpers.js');

before(async () => {
  await startStubAiService();
  await startTestServer();
  resetStore();
});
after(async () => {
  await stopTestServer();
  await stopStubAiService();
  removeDist(dist);
});

// What a first visit fetches: the shell (at any route), its scripts and
// styles, the service worker, and everything the worker precaches.
const APP_FILES = [
  '/',
  '/market',
  '/index.html',
  '/sw.js',
  '/manifest.webmanifest',
  '/precache-manifest.json',
  '/icon.svg',
  SCRIPT,
  STYLE,
  IMAGE,
];

describe('the API request budget', () => {
  test('loading the app spends none of it, and the API is still limited', async () => {
    for (let visit = 0; visit < 3; visit += 1) {
      for (const path of APP_FILES) {
        const response = await raw(path, { headers: { 'Accept-Encoding': 'br, gzip' } });
        assert.equal(response.status, 200, path);
        assert.equal(response.headers['ratelimit-limit'], undefined, path);
      }
    }

    // Thirty files later, the API has its whole budget of three.
    const first = await api('/api/catalog');
    assert.equal(first.status, 200);
    assert.equal(first.headers.get('ratelimit-remaining'), '2');
    assert.equal((await api('/api/catalog')).status, 200);
    assert.equal((await api('/api/queries/languages')).status, 200);
    const blocked = await api('/api/catalog');
    assert.equal(blocked.status, 429);

    // The app itself still loads once the API budget is spent.
    for (const path of APP_FILES) {
      assert.equal((await raw(path)).status, 200, path);
    }
    assert.equal((await api('/health')).status, 200);
  });
});
