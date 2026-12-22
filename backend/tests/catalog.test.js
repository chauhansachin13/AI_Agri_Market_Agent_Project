import assert from 'node:assert/strict';
import { after, before, beforeEach, describe, test } from 'node:test';

import {
  STUB_LANGUAGES,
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
  stub.failing.clear();
  stub.delayMs = 0;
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

describe('GET /api/queries/languages', () => {
  const languageCalls = () => stub.calls.filter((call) => call.path === '/languages');

  test("passes the AI service's list through unchanged", async () => {
    const { status, data, headers } = await api('/api/queries/languages');
    assert.equal(status, 200);
    assert.deepEqual(data, STUB_LANGUAGES);
    assert.equal(headers.get('cache-control'), 'public, max-age=3600');
  });

  test('fetches the list once per gateway process', async () => {
    const first = await api('/api/queries/languages');
    const second = await api('/api/queries/languages');
    assert.deepEqual(second.data, first.data);
    assert.equal(second.headers.get('cache-control'), 'public, max-age=3600');
    assert.equal(languageCalls().length, 1);
  });

  test('requests that arrive together share one fetch', async () => {
    // The home screen asks twice as it loads, before either answer is back.
    stub.delayMs = 100;
    const answers = await Promise.all([
      api('/api/queries/languages'),
      api('/api/queries/languages'),
    ]);
    assert.deepEqual(answers.map((answer) => answer.status), [200, 200]);
    assert.equal(languageCalls().length, 1);
  });

  test('a failed fetch is not remembered', async () => {
    stub.failing.add('/languages');
    const failed = await api('/api/queries/languages');
    assert.equal(failed.status, 502);
    assert.equal(failed.headers.get('cache-control'), null);

    stub.failing.delete('/languages');
    const recovered = await api('/api/queries/languages');
    assert.equal(recovered.status, 200);
    assert.deepEqual(recovered.data, STUB_LANGUAGES);
    assert.equal(languageCalls().length, 2);
  });
});
