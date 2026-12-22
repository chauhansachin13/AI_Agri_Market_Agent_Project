import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { after, before, beforeEach, describe, test } from 'node:test';

import express from 'express';

import { makeDist, removeDist } from './dist-fixture.js';

// Before the app is imported: it looks for the build once, at load.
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
const { resetWakeState, wakeAiService, wakeIfIdle } = await import('../src/services/aiClient.js');

const SERVER = fileURLToPath(new URL('../src/server.js', import.meta.url));
const MINUTE = 60 * 1000;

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
  resetWakeState();
  stub.calls.length = 0;
  stub.failing.clear();
});

const wakes = () => stub.calls.filter((call) => call.path === '/languages');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function until(check, what, ms = 5000) {
  const deadline = Date.now() + ms;
  while (!check()) {
    if (Date.now() > deadline) throw new Error(`timed out waiting for ${what}`);
    await sleep(10);
  }
}

describe('waking the AI service when a visitor arrives', () => {
  test('the app shell wakes an AI service nothing has asked for 4 minutes', async () => {
    assert.equal((await raw('/')).status, 200);
    await until(() => wakes().length === 1, 'a wake request');
  });

  test('so does a direct request for index.html', async () => {
    assert.equal((await raw('/index.html')).status, 200);
    await until(() => wakes().length === 1, 'a wake request');
  });

  test('more visitors in the same minute send no more wakes', async () => {
    await raw('/');
    await until(() => wakes().length === 1, 'a wake request');
    await raw('/market');
    await raw('/');
    await raw('/index.html');
    await sleep(100);
    assert.equal(wakes().length, 1);
  });

  test('an AI service asked something recently is not woken', async () => {
    assert.equal((await api('/api/mandis?crop=Wheat')).status, 200);
    await raw('/');
    await sleep(100);
    assert.equal(wakes().length, 0);
  });

  test('the shell is sent without waiting for the wake', { timeout: 5000 }, async () => {
    // An AI service that holds every request until released.
    const held = [];
    const slow = express();
    slow.get('/languages', (_req, res) => held.push(res));
    const server = await new Promise((resolve) => {
      const listening = slow.listen(0, () => resolve(listening));
    });
    process.env.AI_SERVICE_URL = `http://127.0.0.1:${server.address().port}`;
    try {
      assert.equal((await raw('/')).status, 200);
      await until(() => held.length === 1, 'the held wake request');
    } finally {
      process.env.AI_SERVICE_URL = stub.url;
      for (const res of held) res.json({});
      await new Promise((resolve) => server.close(resolve));
    }
  });
});

describe('when to wake', () => {
  test('idle means about 4 minutes without a request', async () => {
    assert.equal((await api('/api/prices/trend?crop=Wheat')).status, 200);
    const now = Date.now();
    assert.equal(wakeIfIdle(now + 3 * MINUTE), null);
    const wake = wakeIfIdle(now + 4 * MINUTE + 1000);
    assert.ok(wake);
    await wake;
    assert.equal(wakes().length, 1);
  });

  test('an answered wake counts as a request', async () => {
    const start = Date.now();
    await wakeIfIdle(start);
    assert.equal(wakeIfIdle(start + 2 * MINUTE), null);
    await wakeIfIdle(start + 5 * MINUTE);
    assert.equal(wakes().length, 2);
  });

  test('a failing AI service is tried at most once a minute, and logged once', async (t) => {
    const warn = t.mock.method(console, 'warn', () => {});
    stub.failing.add('/languages');
    const start = Date.now();
    await wakeIfIdle(start);
    assert.equal(wakeIfIdle(start + MINUTE - 1000), null);
    await wakeIfIdle(start + MINUTE);
    assert.equal(wakes().length, 2);
    assert.equal(warn.mock.callCount(), 1);
    assert.match(String(warn.mock.calls[0].arguments[0]), /could not wake the AI service/);

    // Once it answers again, a new failure is worth a new line.
    stub.failing.delete('/languages');
    await wakeIfIdle(start + 2 * MINUTE);
    stub.failing.add('/languages');
    await wakeIfIdle(start + 7 * MINUTE);
    assert.equal(wakes().length, 4);
    assert.equal(warn.mock.callCount(), 2);
  });

  test('a wake never throws, even with no AI service at all', async (t) => {
    const warn = t.mock.method(console, 'warn', () => {});
    const closedPort = await new Promise((resolve) => {
      const server = http.createServer().listen(0, () => {
        const { port } = server.address();
        server.close(() => resolve(port));
      });
    });
    process.env.AI_SERVICE_URL = `http://127.0.0.1:${closedPort}`;
    try {
      await assert.doesNotReject(wakeAiService());
      assert.equal(warn.mock.callCount(), 1);
    } finally {
      process.env.AI_SERVICE_URL = stub.url;
    }
  });
});

describe('starting the gateway', () => {
  test('it wakes the AI service as soon as it is listening', { timeout: 20000 }, async () => {
    const gateway = spawn(process.execPath, [SERVER], {
      // A folder with no .env, so only these settings apply.
      cwd: path.dirname(dist),
      env: { ...process.env, PORT: '0', AI_SERVICE_URL: stub.url },
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let output = '';
    gateway.stdout.on('data', (chunk) => (output += chunk));
    gateway.stderr.on('data', (chunk) => (output += chunk));
    const exited = new Promise((resolve) => gateway.on('exit', resolve));
    try {
      await until(() => wakes().length === 1, 'the startup wake', 15000).catch((error) => {
        throw new Error(`${error.message}; the gateway said: ${output}`);
      });
      await until(() => /listening on port/.test(output), 'the listening line');
    } finally {
      gateway.kill('SIGTERM');
      await exited;
    }
  });
});
