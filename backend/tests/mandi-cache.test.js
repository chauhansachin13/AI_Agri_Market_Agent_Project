import './setup-env.js';

import assert from 'node:assert/strict';
import { beforeEach, describe, test } from 'node:test';

import { config } from '../src/config/index.js';
import { cacheStats, invalidateCache, priceTtl, withCache } from '../src/services/mandiCache.js';

beforeEach(() => invalidateCache());

const answer = (value) => async () => value;

describe('the mandi price cache', () => {
  test('keeps an entry for its lifetime, then sweeps it out', async (t) => {
    t.mock.timers.enable({ apis: ['Date'], now: Date.now() });
    const ttl = config.mandiCacheTtlMs;
    // Keys asked for once, as a client naming any crop or place makes them.
    await withCache('prices', { crop: 'Zz1' }, answer(['first']));
    await withCache('prices', { crop: 'Zz2' }, answer(['second']));

    t.mock.timers.tick(ttl - 1);
    const again = await withCache('prices', { crop: 'Zz1' }, answer(['not asked']));
    assert.deepEqual(again, { value: ['first'], cached: true });
    assert.equal(cacheStats().entries, 2);

    // Expired and never asked for again: the next lookup of anything removes
    // them, where before they stayed until the gateway restarted.
    t.mock.timers.tick(2);
    await withCache('prices', { crop: 'Onion' }, answer(['fresh']));
    assert.deepEqual(cacheStats(), { entries: 1, live: 1, ttlMs: ttl });
  });

  test('keeps reference prices at most 5 minutes and live ones for the full lifetime', () => {
    const reference = [{ market: 'Kesamudram', source: 'sample' }];
    const live = [reference[0], { market: 'Narsampet', source: 'agmarknet' }];
    assert.equal(priceTtl(live), config.mandiCacheTtlMs);
    assert.equal(priceTtl(reference), Math.min(config.mandiCacheTtlMs, 5 * 60 * 1000));
    assert.equal(priceTtl([]), Math.min(config.mandiCacheTtlMs, 5 * 60 * 1000));
    assert.equal(priceTtl(undefined), Math.min(config.mandiCacheTtlMs, 5 * 60 * 1000));
  });

  test('gives each entry the lifetime its value earns', async (t) => {
    t.mock.timers.enable({ apis: ['Date'], now: Date.now() });
    const short = (value) => (value.length ? 10_000 : 1_000);
    await withCache('prices', { crop: 'Onion' }, answer([]), { ttlMs: short });
    await withCache('prices', { crop: 'Tomato' }, answer(['kept']), { ttlMs: short });

    t.mock.timers.tick(1_000);
    const onion = await withCache('prices', { crop: 'Onion' }, answer(['new']), { ttlMs: short });
    const tomato = await withCache('prices', { crop: 'Tomato' }, answer(['new']), { ttlMs: short });
    assert.deepEqual(onion, { value: ['new'], cached: false });
    assert.deepEqual(tomato, { value: ['kept'], cached: true });
  });
});
