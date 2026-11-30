import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';

// Before any module reads the config: a budget small enough to exhaust here.
process.env.SIGN_IN_FAILURES_MAX = '3';

const { api, resetStore, startStubAiService, startTestServer, stopStubAiService, stopTestServer } =
  await import('./helpers.js');

before(async () => {
  await startStubAiService();
  await startTestServer();
  resetStore();
});
after(async () => {
  await stopTestServer();
  await stopStubAiService();
});

const login = (password) =>
  api('/api/auth/login', { method: 'POST', body: { phone: '9000002001', password } });

describe('sign-in attempts', () => {
  test('a correct sign-in is never counted against the budget', async () => {
    const created = await api('/api/auth/register', {
      method: 'POST',
      body: { name: 'Limit Test', phone: '9000002001', password: 'right-password-1' },
    });
    assert.equal(created.status, 201);
    for (let i = 0; i < 5; i += 1) {
      assert.equal((await login('right-password-1')).status, 200);
    }
  });

  test('repeated wrong passwords are refused once the budget is spent', async () => {
    for (let i = 0; i < 3; i += 1) {
      assert.equal((await login('wrong-password')).status, 401);
    }
    const blocked = await login('wrong-password');
    assert.equal(blocked.status, 429);
    assert.match(blocked.data.error, /Too many failed sign-in attempts/);
    // The rest of the API is unaffected.
    assert.equal((await api('/api/catalog')).status, 200);
  });
});
