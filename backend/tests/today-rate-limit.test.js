import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';

// Before any module reads the config: an API budget of 24 makes the budget of
// GET /api/mandis/today 24 / 12 = 2 requests that look prices up.
process.env.RATE_LIMIT_MAX = '24';

const { api, resetStore, startStubAiService, startTestServer, stopStubAiService, stopTestServer } =
  await import('./helpers.js');

let stub;

before(async () => {
  stub = await startStubAiService();
  await startTestServer();
  resetStore();
});
after(async () => {
  await stopTestServer();
  await stopStubAiService();
});

const lookups = () => stub.calls.filter((call) => call.path === '/mandi/prices').length;
const today = (district) =>
  api(`/api/mandis/today?state=Telangana&district=${district}&crops=Onion`);

describe('the budget of GET /api/mandis/today', () => {
  test('only requests that make the AI service look prices up spend it', async () => {
    // Without a budget of its own, each of the API's 24 requests could make
    // 24 lookups here: 12 crops, each in the district and then the state.

    // A place not asked about yet: one lookup, and the first of the two.
    assert.equal((await today('Warangal')).status, 200);
    assert.equal(lookups(), 1);
    // The same place again comes from the gateway's cache, and is free.
    for (let visit = 0; visit < 4; visit += 1) {
      assert.equal((await today('Warangal')).status, 200);
    }
    // So is a request refused before any lookup.
    assert.equal((await api('/api/mandis/today')).status, 400);

    // A second new place spends the rest, and a third is refused unasked.
    assert.equal((await today('Khammam')).status, 200);
    assert.equal(lookups(), 2);
    assert.equal((await today('Karimnagar')).status, 429);
    assert.equal(lookups(), 2);

    // The rest of the API keeps its own budget.
    assert.equal((await api('/api/mandis?crop=Onion&state=Telangana')).status, 200);
  });
});
