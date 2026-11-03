import assert from 'node:assert/strict';
import { after, before, beforeEach, describe, test } from 'node:test';

import {
  api,
  resetStore,
  startStubAiService,
  startTestServer,
  stopStubAiService,
  stopTestServer,
} from './helpers.js';

let stub;

before(async () => {
  stub = await startStubAiService();
  await startTestServer();
});
after(async () => {
  await stopTestServer();
  await stopStubAiService();
});
beforeEach(() => {
  resetStore();
  stub.calls.length = 0;
});

describe('GET /api/catalog', () => {
  test('passes the AI service catalog through', async () => {
    const { status, data, headers } = await api('/api/catalog');
    assert.equal(status, 200);
    assert.equal(data.crops[0].commodity, 'Wheat');
    assert.deepEqual(data.states[0].districts, ['Gaya', 'Patna']);
    assert.match(headers.get('cache-control'), /max-age/);
  });

  test('fetches the catalog once per gateway process', async () => {
    await api('/api/catalog');
    await api('/api/catalog');
    assert.equal(stub.calls.filter((call) => call.path === '/catalog').length, 1);
  });
});
