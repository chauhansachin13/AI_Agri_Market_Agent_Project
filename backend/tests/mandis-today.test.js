import assert from 'node:assert/strict';
import { after, afterEach, before, beforeEach, describe, test } from 'node:test';

import {
  api,
  resetStore,
  startStubAiService,
  startTestServer,
  stopStubAiService,
  stopTestServer,
} from './helpers.js';
import { setTodayDeadline } from '../src/routes/mandis.js';

const record = (market, district, modal_price, source = 'agmarknet') => ({
  state: 'Telangana',
  district,
  market,
  commodity: 'Stub',
  variety: 'Other',
  grade: 'FAQ',
  arrival_date: '2026-12-22',
  min_price: modal_price - 100,
  max_price: modal_price + 100,
  modal_price,
  price_range: 200,
  source,
});

// What the stub's mandis have, per crop: Warangal's records, then the whole
// state's. 'down' answers 500; a crop that is not listed has no records.
const MARKET = {
  // Warangal has live prices: its best live one wins over a higher sample
  // price, and the state is not asked.
  Onion: {
    district: [
      record('Warangal', 'Warangal', 1800),
      record('Enumamula', 'Warangal', 2100),
      record('Kesamudram', 'Warangal', 2600, 'sample'),
    ],
    state: [record('Bowenpally', 'Hyderabad', 2400)],
  },
  // Warangal has sample data only and the state has live prices: the
  // state's best live one.
  Potato: {
    district: [record('Warangal', 'Warangal', 1500, 'sample')],
    state: [
      record('Bowenpally', 'Hyderabad', 1700),
      record('Gudimalkapur', 'Hyderabad', 1900),
      record('Khammam', 'Khammam', 2500, 'sample'),
    ],
  },
  // Nothing live anywhere: Warangal's own best.
  Tomato: {
    district: [
      record('Warangal', 'Warangal', 900, 'sample'),
      record('Hanamkonda', 'Warangal', 1100, 'sample'),
    ],
    state: [record('Bowenpally', 'Hyderabad', 1500, 'sample')],
  },
  // Nothing for Warangal: the state's, live or not.
  Wheat: { district: [], state: [record('Hyderabad', 'Hyderabad', 2600, 'sample')] },
  'Paddy(Dhan)(Common)': { district: 'down', state: 'down' },
  // Warangal's lookup fails; the state's still counts.
  Garlic: { district: 'down', state: [record('Bowenpally', 'Hyderabad', 9000)] },
  // Records that are not records.
  Ginger: { district: [null], state: [null] },
};

const ROWS = {
  Onion: { commodity: 'Onion', price: 2100, market: 'Enumamula', district: 'Warangal', live: true },
  Potato: {
    commodity: 'Potato',
    price: 1900,
    market: 'Gudimalkapur',
    district: 'Hyderabad',
    live: true,
  },
  Tomato: {
    commodity: 'Tomato',
    price: 1100,
    market: 'Hanamkonda',
    district: 'Warangal',
    live: false,
  },
  Wheat: {
    commodity: 'Wheat',
    price: 2600,
    market: 'Hyderabad',
    district: 'Hyderabad',
    live: false,
  },
};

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
  stub.prices = ({ crop, district }) => {
    const records = MARKET[crop]?.[district ? 'district' : 'state'] ?? [];
    return records === 'down' ? null : records;
  };
});

const lookups = (crop) =>
  stub.calls
    .filter((call) => call.path === '/mandi/prices' && (!crop || call.query.crop === crop))
    .map((call) => call.query);

async function until(check, what, ms = 5000) {
  const deadline = Date.now() + ms;
  while (!check()) {
    if (Date.now() > deadline) throw new Error(`timed out waiting for ${what}`);
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
}

const WARANGAL = '/api/mandis/today?state=Telangana&district=Warangal';

describe('GET /api/mandis/today', () => {
  test("picks each crop's rate as the home screen did, in crop order", async () => {
    const { status, data } = await api(WARANGAL);
    assert.equal(status, 200);
    // Paddy's lookups fail and Maize has no data, so both are left out.
    assert.deepEqual(data, {
      state: 'Telangana',
      district: 'Warangal',
      rows: [ROWS.Onion, ROWS.Potato, ROWS.Tomato, ROWS.Wheat],
    });
  });

  test('asks the state only when the district has no live price', async () => {
    await api(WARANGAL);
    const district = { state: 'Telangana', district: 'Warangal', limit: '12' };
    const state = { state: 'Telangana', limit: '12' };
    assert.deepEqual(lookups('Onion'), [{ crop: 'Onion', ...district }]);
    assert.deepEqual(lookups('Potato'), [
      { crop: 'Potato', ...district },
      { crop: 'Potato', ...state },
    ]);
    assert.deepEqual(lookups('Maize'), [
      { crop: 'Maize', ...district },
      { crop: 'Maize', ...state },
    ]);
    // The six home-screen crops and nothing else.
    assert.deepEqual(
      [...new Set(lookups().map((query) => query.crop))],
      ['Onion', 'Potato', 'Tomato', 'Wheat', 'Paddy(Dhan)(Common)', 'Maize'],
    );
  });

  test('without a district, only the state is asked', async () => {
    const { data } = await api('/api/mandis/today?state=Telangana&crops=Onion');
    assert.deepEqual(data, {
      state: 'Telangana',
      district: null,
      rows: [
        {
          commodity: 'Onion',
          price: 2400,
          market: 'Bowenpally',
          district: 'Hyderabad',
          live: true,
        },
      ],
    });
    assert.deepEqual(lookups(), [{ crop: 'Onion', state: 'Telangana', limit: '12' }]);
  });

  test("a failed district lookup still lets the state's price through", async () => {
    const { headers, data } = await api(`${WARANGAL}&crops=Garlic`);
    assert.deepEqual(data.rows, [
      { commodity: 'Garlic', price: 9000, market: 'Bowenpally', district: 'Hyderabad', live: true },
    ]);
    // Warangal's own price might have been better, so the browser asks again.
    assert.equal(headers.get('cache-control'), 'no-store');
  });

  test('takes every crop asked for, in that order, skipping empty entries', async () => {
    const { data } = await api(`${WARANGAL}&crops=Wheat,,%20Onion,Wheat,`);
    assert.deepEqual(data.rows, [ROWS.Wheat, ROWS.Onion, ROWS.Wheat]);
    // The repeat shares the first one's lookups: Warangal's, then the state's.
    assert.equal(lookups('Wheat').length, 2);
  });

  test('a crop with no data or a failing lookup is left out, not an error', async () => {
    const crops = encodeURIComponent('Maize,Paddy(Dhan)(Common),Tomato');
    const { status, data } = await api(`${WARANGAL}&crops=${crops}`);
    assert.equal(status, 200);
    assert.deepEqual(data.rows, [ROWS.Tomato]);
  });

  test('a crop whose records cannot be read is left out too', async () => {
    const { status, headers, data } = await api(`${WARANGAL}&crops=Ginger,Onion`);
    assert.equal(status, 200);
    assert.deepEqual(data.rows, [ROWS.Onion]);
    assert.equal(headers.get('cache-control'), 'no-store');
  });

  test('an AI service that is down gives a 502 that nothing keeps', async () => {
    stub.failing.add('/mandi/prices');
    const { status, headers, data } = await api(WARANGAL);
    // Not an empty 200: the service worker shows its last good copy for a
    // 5xx, where it would have kept an empty list in place of real figures.
    assert.equal(status, 502);
    assert.equal(headers.get('cache-control'), 'no-store');
    assert.match(data.error, /could not be fetched/);
  });

  test('failed lookups with no data for the other crops are a 502 too', async () => {
    // Paddy's lookups fail and Maize has no data: nothing to show is not
    // known to be an empty market.
    const crops = encodeURIComponent('Paddy(Dhan)(Common),Maize');
    const { status, headers } = await api(`${WARANGAL}&crops=${crops}`);
    assert.equal(status, 502);
    assert.equal(headers.get('cache-control'), 'no-store');
  });

  test('requires a state', async () => {
    for (const query of ['', '?district=Warangal', '?state=', '?state=%20%20']) {
      const { status, data } = await api(`/api/mandis/today${query}`);
      assert.equal(status, 400, query);
      assert.match(data.error, /state is required/);
    }
    assert.equal(lookups().length, 0);
  });

  test('takes at most 12 crops, repeats counted', async () => {
    const names = Array.from({ length: 13 }, (_, i) => `Crop${i}`);
    const tooMany = await api(`${WARANGAL}&crops=${names.join(',')}`);
    assert.equal(tooMany.status, 400);
    assert.match(tooMany.data.error, /12/);
    const repeated = await api(`${WARANGAL}&crops=${Array(13).fill('Onion').join(',')}`);
    assert.equal(repeated.status, 400);
    assert.equal(lookups().length, 0);

    const twelve = await api(`${WARANGAL}&crops=${names.slice(0, 12).join(',')}`);
    assert.equal(twelve.status, 200);
  });

  test('a complete answer may be kept by the browser for five minutes', async () => {
    const { headers } = await api(`${WARANGAL}&crops=Onion,Potato,Maize`);
    assert.equal(headers.get('cache-control'), 'private, max-age=300');
  });

  test('so may one that found no data, every lookup having answered', async () => {
    const { status, headers, data } = await api(`${WARANGAL}&crops=Maize`);
    assert.equal(status, 200);
    assert.deepEqual(data.rows, []);
    assert.equal(headers.get('cache-control'), 'private, max-age=300');
  });

  test('one missing a crop whose lookups failed may not be kept', async () => {
    // Paddy's lookups fail; the other crops still show.
    const { status, headers, data } = await api(WARANGAL);
    assert.equal(status, 200);
    assert.equal(data.rows.length, 4);
    assert.equal(headers.get('cache-control'), 'no-store');
  });

  test('fills the same cache entries as GET /api/mandis', async () => {
    await api(WARANGAL);
    const before = lookups().length;
    const district = await api('/api/mandis?crop=Onion&state=Telangana&district=Warangal&limit=12');
    const state = await api('/api/mandis?crop=Potato&state=Telangana&limit=12');
    assert.equal(district.headers.get('x-cache'), 'HIT');
    assert.equal(state.headers.get('x-cache'), 'HIT');
    assert.equal(lookups().length, before);
  });

  test('reuses what GET /api/mandis already fetched', async () => {
    await api('/api/mandis?crop=Onion&state=Telangana&district=Warangal&limit=12');
    const { data } = await api(`${WARANGAL}&crops=Onion`);
    assert.deepEqual(data.rows, [ROWS.Onion]);
    assert.equal(lookups('Onion').length, 1);
  });
});

describe('GET /api/mandis/today with a slow AI service', () => {
  // The real deadline is 30 s; this one is long enough for the answers that
  // are not held back, and short enough to wait for.
  const DEADLINE_MS = 500;
  // The stub's answers held back, each released by calling it.
  const held = [];
  const hold = (records) => new Promise((resolve) => held.push(() => resolve(records)));
  const release = () => held.splice(0).forEach((resume) => resume());

  beforeEach(() => setTodayDeadline(DEADLINE_MS));
  afterEach(() => {
    setTodayDeadline();
    release(); // so no request to the stub is left open
  });

  test(
    'answers by its deadline with the crops that are ready, and not to be kept',
    { timeout: 10000 },
    async () => {
      const market = stub.prices;
      // Only Warangal's tomato lookup is slow.
      stub.prices = (query) =>
        query.crop === 'Tomato' && query.district ? hold(market(query)) : market(query);
      const crops = 'Onion,Potato,Tomato,Wheat';

      const partial = await api(`${WARANGAL}&crops=${crops}`);
      assert.equal(partial.status, 200);
      assert.deepEqual(partial.data.rows, [ROWS.Onion, ROWS.Potato, ROWS.Wheat]);
      assert.equal(partial.headers.get('cache-control'), 'no-store');

      // The slow lookup goes on after the answer, the state's after it, and
      // both land in the cache: the next visit is whole without asking again.
      release();
      await until(() => lookups('Tomato').length === 2, "the tomato's state lookup");
      const asked = lookups().length;
      const whole = await api(`${WARANGAL}&crops=${crops}`);
      assert.equal(whole.status, 200);
      assert.deepEqual(whole.data.rows, [ROWS.Onion, ROWS.Potato, ROWS.Tomato, ROWS.Wheat]);
      assert.equal(whole.headers.get('cache-control'), 'private, max-age=300');
      assert.equal(lookups().length, asked);
    },
  );

  test(
    'with nothing ready by its deadline it answers 502, and the next visit is whole',
    { timeout: 10000 },
    async () => {
      const market = stub.prices;
      stub.prices = (query) => hold(market(query));

      const late = await api(`${WARANGAL}&crops=Onion`);
      assert.equal(late.status, 502);
      assert.equal(late.headers.get('cache-control'), 'no-store');
      assert.match(late.data.error, /could not be fetched/);

      release();
      const whole = await api(`${WARANGAL}&crops=Onion`);
      assert.equal(whole.status, 200);
      assert.deepEqual(whole.data.rows, [ROWS.Onion]);
      assert.equal(lookups('Onion').length, 1);
    },
  );
});
