import assert from 'node:assert/strict';
import fs from 'node:fs';
import zlib from 'node:zlib';
import { after, before, beforeEach, describe, test } from 'node:test';

import {
  GZIP_ONLY,
  IMAGE,
  SCRIPT,
  SHELL,
  STYLE,
  distFile,
  makeDist,
  readDist,
  removeDist,
} from './dist-fixture.js';

// Before the app is imported: it looks for the build once, at load.
const dist = makeDist();
process.env.FRONTEND_DIST = dist;

const { raw, resetStore, startStubAiService, startTestServer, stopStubAiService, stopTestServer } =
  await import('./helpers.js');
const { shouldCompress } = await import('../src/app.js');
const { acceptedCopies } = await import('../src/static.js');

let stub;

before(async () => {
  stub = await startStubAiService();
  await startTestServer();
});
after(async () => {
  await stopTestServer();
  await stopStubAiService();
  removeDist(dist);
});
beforeEach(() => {
  resetStore();
  stub.calls.length = 0;
  stub.prices = null;
});

const CHROME = 'gzip, deflate, br, zstd';
const IMMUTABLE = 'public, max-age=31536000, immutable';
const JS_TYPE = 'application/javascript; charset=UTF-8';

const get = (path, acceptEncoding, extra = {}) =>
  raw(path, {
    ...extra,
    headers: acceptEncoding === undefined ? {} : { 'Accept-Encoding': acceptEncoding },
  });

function assertPlain(response, path) {
  assert.equal(response.status, 200);
  assert.equal(response.headers['content-encoding'], undefined);
  assert.deepEqual(response.body, readDist(dist, path));
}

describe('precompressed assets', () => {
  test('a browser that takes brotli gets the brotli copy, sent as it is', async () => {
    // Chrome lists gzip first, but brotli is the smaller copy.
    const response = await get(SCRIPT, CHROME);
    const copy = readDist(dist, `${SCRIPT}.br`);
    assert.equal(response.status, 200);
    assert.equal(response.headers['content-encoding'], 'br');
    // Byte for byte the file on disk: never compressed a second time.
    assert.deepEqual(response.body, copy);
    assert.equal(Number(response.headers['content-length']), copy.length);
    assert.deepEqual(zlib.brotliDecompressSync(response.body), readDist(dist, SCRIPT));
  });

  test("the copy is labelled with the original's type and caching", async () => {
    const response = await get(SCRIPT, CHROME);
    assert.equal(response.headers['content-type'], JS_TYPE);
    assert.equal(response.headers['cache-control'], IMMUTABLE);
    assert.match(response.headers.vary, /Accept-Encoding/);
  });

  test('a stylesheet keeps the stylesheet type', async () => {
    const response = await get(STYLE, 'br');
    assert.equal(response.headers['content-encoding'], 'br');
    assert.equal(response.headers['content-type'], 'text/css; charset=UTF-8');
    assert.deepEqual(response.body, readDist(dist, `${STYLE}.br`));
  });

  test('a browser that takes only gzip gets the gzip copy', async () => {
    const response = await get(SCRIPT, 'gzip, deflate');
    const copy = readDist(dist, `${SCRIPT}.gz`);
    assert.equal(response.headers['content-encoding'], 'gzip');
    assert.deepEqual(response.body, copy);
    assert.equal(Number(response.headers['content-length']), copy.length);
    assert.equal(response.headers['content-type'], JS_TYPE);
    assert.equal(response.headers['cache-control'], IMMUTABLE);
    assert.match(response.headers.vary, /Accept-Encoding/);
  });

  test('q=0 refuses a coding', async () => {
    const noBrotli = await get(SCRIPT, 'br;q=0, gzip');
    assert.equal(noBrotli.headers['content-encoding'], 'gzip');
    assert.deepEqual(noBrotli.body, readDist(dist, `${SCRIPT}.gz`));

    const neither = await get(SCRIPT, 'br; q=0, gzip;q=0.000');
    assertPlain(neither, SCRIPT);
  });

  test('a wildcard takes brotli, unless brotli itself is refused', async () => {
    assert.equal((await get(SCRIPT, '*')).headers['content-encoding'], 'br');
    assert.equal((await get(SCRIPT, 'br;q=0, *')).headers['content-encoding'], 'gzip');
    assertPlain(await get(SCRIPT, '*;q=0'), SCRIPT);
  });

  test('without an Accept-Encoding header the plain file is sent', async () => {
    const response = await get(SCRIPT, undefined);
    assertPlain(response, SCRIPT);
    assert.equal(Number(response.headers['content-length']), readDist(dist, SCRIPT).length);
    assert.equal(response.headers['content-type'], JS_TYPE);
    assert.equal(response.headers['cache-control'], IMMUTABLE);
    // The plain file is one of three answers, so caches must key on the header.
    assert.match(response.headers.vary, /Accept-Encoding/);
  });

  test('identity alone gets the plain file', async () => {
    assertPlain(await get(SCRIPT, 'identity'), SCRIPT);
  });

  test('HEAD describes the copy without sending it', async () => {
    const response = await get(SCRIPT, CHROME, { method: 'HEAD' });
    assert.equal(response.status, 200);
    assert.equal(response.headers['content-encoding'], 'br');
    assert.equal(
      Number(response.headers['content-length']),
      readDist(dist, `${SCRIPT}.br`).length,
    );
    assert.equal(response.headers['content-type'], JS_TYPE);
    assert.equal(response.body.length, 0);
  });

  test('an asset with only a gzip copy is sent as gzip to a brotli browser', async () => {
    const response = await get(GZIP_ONLY, CHROME);
    assert.equal(response.headers['content-encoding'], 'gzip');
    assert.deepEqual(response.body, readDist(dist, `${GZIP_ONLY}.gz`));
  });

  test('an asset without copies is served as before', async () => {
    const response = await get(IMAGE, CHROME);
    assertPlain(response, IMAGE);
    assert.equal(response.headers['cache-control'], IMMUTABLE);
  });

  test('a byte range of a copy is a range of the copy', async () => {
    const response = await raw(SCRIPT, {
      headers: { 'Accept-Encoding': 'br', Range: 'bytes=0-99' },
    });
    const copy = readDist(dist, `${SCRIPT}.br`);
    assert.equal(response.status, 206);
    assert.equal(response.headers['content-encoding'], 'br');
    assert.equal(response.headers['content-range'], `bytes 0-99/${copy.length}`);
    assert.deepEqual(response.body, copy.subarray(0, 100));
    assert.match(response.headers.vary, /Accept-Encoding/);
  });

  test('each copy revalidates against its own ETag', async () => {
    const brotli = await get(SCRIPT, CHROME);
    const gzip = await get(SCRIPT, 'gzip');
    assert.ok(brotli.headers.etag);
    assert.notEqual(brotli.headers.etag, gzip.headers.etag);

    const again = await raw(SCRIPT, {
      headers: { 'Accept-Encoding': CHROME, 'If-None-Match': brotli.headers.etag },
    });
    assert.equal(again.status, 304);
    assert.equal(again.body.length, 0);
  });

  test('no asset path reaches a file outside the build', async () => {
    const escapes = [
      '/assets/..%2f..%2fsecret.txt',
      '/assets/../../secret.txt',
      '/assets/%2e%2e/%2e%2e/secret.txt',
    ];
    for (const path of escapes) {
      const response = await get(path, 'br');
      // Whatever comes back (the app shell, compressed or not) is not the file.
      const body =
        response.headers['content-encoding'] === 'br'
          ? zlib.brotliDecompressSync(response.body)
          : response.body;
      assert.doesNotMatch(body.toString(), /not public/, path);
    }
  });

  test('only files inside assets/ are sent as a copy', async () => {
    // express.static resolves this to /notes.txt, which is public anyway; the
    // copy beside it is not an asset and must not be sent in its place.
    const response = await get('/assets/..%2fnotes.txt', 'br');
    assert.equal(response.headers['content-encoding'], undefined);
    assert.equal(response.body.toString(), 'build notes');
  });

  test(
    'a copy that cannot be read gives way to the plain file, with its own validators',
    // Root reads any file, and Windows has no such permission bits.
    { skip: process.platform === 'win32' || process.getuid?.() === 0 },
    async () => {
      const copy = distFile(dist, `${SCRIPT}.br`);
      // Older than the plain file, so a date left over from the copy would show.
      fs.utimesSync(copy, new Date('2001-01-01'), new Date('2001-01-01'));
      const copied = await get(SCRIPT, 'br');
      const plain = await get(SCRIPT, undefined);
      fs.chmodSync(copy, 0o000);
      try {
        const response = await get(SCRIPT, 'br');
        assert.equal(response.status, 200);
        // The compression middleware may encode the plain file itself.
        const body =
          response.headers['content-encoding'] === 'br'
            ? zlib.brotliDecompressSync(response.body)
            : response.body;
        assert.deepEqual(body, readDist(dist, SCRIPT));
        assert.equal(response.headers['content-type'], JS_TYPE);
        assert.equal(response.headers['cache-control'], IMMUTABLE);
        assert.equal(response.headers.etag, plain.headers.etag);
        assert.equal(response.headers['last-modified'], plain.headers['last-modified']);

        // Resuming a download of the copy must not get bytes of the plain
        // file under the copy's validator: the whole file comes instead.
        const resumed = await raw(SCRIPT, {
          headers: {
            'Accept-Encoding': 'br',
            Range: 'bytes=0-99',
            'If-Range': copied.headers.etag,
          },
        });
        assert.equal(resumed.status, 200);
        assert.equal(resumed.headers['content-range'], undefined);
      } finally {
        fs.chmodSync(copy, 0o644);
      }
    },
  );
});

describe('reading Accept-Encoding', () => {
  const codings = (header) => acceptedCopies(header).map((copy) => copy.coding);

  test('brotli first whenever it is taken, then gzip', () => {
    assert.deepEqual(codings('gzip, deflate, br, zstd'), ['br', 'gzip']);
    assert.deepEqual(codings('gzip;q=1, br;q=0.1'), ['br', 'gzip']);
    assert.deepEqual(codings('x-gzip'), ['gzip']);
    assert.deepEqual(codings('GZIP'), ['gzip']);
  });

  test('nothing is taken from no header, an empty one, or refusals', () => {
    assert.deepEqual(codings(undefined), []);
    assert.deepEqual(codings(''), []);
    assert.deepEqual(codings('identity'), []);
    assert.deepEqual(codings('deflate'), []);
    assert.deepEqual(codings('br;q=0, gzip;q=0'), []);
    assert.deepEqual(codings('*;q=0'), []);
    assert.deepEqual(codings('br;q=nonsense'), []);
  });
});

describe('compressing dynamic responses', () => {
  // About 6 KB of JSON, well over the threshold.
  const manyRecords = () =>
    Array.from({ length: 40 }, (_, i) => ({
      state: 'Telangana',
      district: 'Warangal',
      market: `Market ${i}`,
      commodity: 'Onion',
      arrival_date: '2026-12-22',
      min_price: 1500 + i,
      max_price: 1900 + i,
      modal_price: 1700 + i,
      source: 'agmarknet',
    }));

  test('JSON over 1 KB is compressed for a browser that takes it', async () => {
    stub.prices = manyRecords;
    const response = await get('/api/mandis?crop=Onion&state=Telangana', 'gzip');
    assert.equal(response.status, 200);
    assert.equal(response.headers['content-encoding'], 'gzip');
    assert.match(response.headers.vary, /Accept-Encoding/);
    const body = JSON.parse(zlib.gunzipSync(response.body));
    assert.equal(body.records.length, 40);
  });

  test('a brotli browser gets brotli JSON, the same data', async () => {
    stub.prices = manyRecords;
    const plain = await get('/api/mandis?crop=Onion&state=Telangana', undefined);
    const brotli = await get('/api/mandis?crop=Onion&state=Telangana', CHROME);
    assert.equal(plain.headers['content-encoding'], undefined);
    assert.equal(brotli.headers['content-encoding'], 'br');
    assert.ok(brotli.body.length < plain.body.length / 2);
    assert.deepEqual(
      JSON.parse(zlib.brotliDecompressSync(brotli.body)).records,
      JSON.parse(plain.body).records,
    );
  });

  test('a small response is sent as it is', async () => {
    const response = await get('/api/mandis/cache-stats', CHROME);
    assert.equal(response.status, 200);
    assert.equal(response.headers['content-encoding'], undefined);
    assert.ok(JSON.parse(response.body));
  });

  test('the app shell is compressed and still never cached', async () => {
    const response = await get('/market', 'gzip');
    assert.equal(response.headers['content-encoding'], 'gzip');
    assert.equal(response.headers['cache-control'], 'no-cache');
    assert.equal(zlib.gunzipSync(response.body).toString(), SHELL);
  });

  test('a byte range of a plain file is sent as those bytes', async () => {
    // Over the threshold, or it would go out plain whatever the rule.
    const response = await raw('/sw.js', {
      headers: { 'Accept-Encoding': 'gzip', Range: 'bytes=0-1999' },
    });
    assert.equal(response.status, 206);
    assert.equal(response.headers['content-encoding'], undefined);
    assert.deepEqual(response.body, readDist(dist, '/sw.js').subarray(0, 2000));
  });

  test('event streams and partial responses are never compressed', () => {
    const response = (status, type) => ({
      statusCode: status,
      getHeader: (name) => (name.toLowerCase() === 'content-type' ? type : undefined),
    });
    assert.equal(shouldCompress({}, response(200, 'application/json; charset=utf-8')), true);
    assert.equal(shouldCompress({}, response(200, 'text/html; charset=UTF-8')), true);
    assert.equal(shouldCompress({}, response(200, 'text/event-stream')), false);
    assert.equal(shouldCompress({}, response(206, 'application/javascript')), false);
    assert.equal(shouldCompress({}, response(200, 'image/png')), false);
  });
});
