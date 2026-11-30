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

async function forwardedContext(context) {
  const { status } = await api('/api/queries', {
    method: 'POST',
    body: { query: 'should I sell now?', context },
  });
  assert.equal(status, 200);
  const call = stub.calls.find((entry) => entry.path === '/agent/query');
  return call.body.context;
}

describe('conversation context', () => {
  test('the previous answer’s crop, place and intent reach the AI service', async () => {
    const context = { crop: 'Onion', state: 'Maharashtra', district: 'Nashik', intent: 'price_query' };
    assert.deepEqual(await forwardedContext(context), context);
  });

  test('only the known fields pass, as short strings', async () => {
    const forwarded = await forwardedContext({
      crop: '  Onion ',
      state: 42,
      district: 'x'.repeat(200),
      intent: 'drop_table',
      token: 'should never be forwarded',
    });
    assert.deepEqual(forwarded, { crop: 'Onion' });
  });

  test('a missing or malformed context is sent as null', async () => {
    assert.equal(await forwardedContext(undefined), null);
    assert.equal(await forwardedContext(['Onion']), null);
    assert.equal(await forwardedContext('Onion'), null);
    assert.equal(await forwardedContext({ intent: 'unknown' }), null);
  });
});
