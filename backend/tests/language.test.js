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
});

let phone = 9000001000;
function account(extra = {}) {
  phone += 1;
  return { name: 'Language Test', phone: String(phone), password: 'test-password-1', ...extra };
}

describe('answer language on the account', () => {
  test('a new account answers in the language each question is asked in', async () => {
    // Defaulting every account to Hindi answered Tamil and Marathi farmers
    // in Hindi until they found the setting.
    const { status, data } = await api('/api/auth/register', { method: 'POST', body: account() });
    assert.equal(status, 201);
    assert.equal(data.user.preferredLanguage, 'auto');
  });

  test('any supported language can be chosen at sign-up', async () => {
    const { data } = await api('/api/auth/register', {
      method: 'POST',
      body: account({ preferredLanguage: 'ta' }),
    });
    assert.equal(data.user.preferredLanguage, 'ta');
  });

  test('an unknown code falls back to auto rather than to Hindi', async () => {
    const { data } = await api('/api/auth/register', {
      method: 'POST',
      body: account({ preferredLanguage: 'xx' }),
    });
    assert.equal(data.user.preferredLanguage, 'auto');
  });

  test('the profile accepts every supported language and rejects others', async () => {
    const { data } = await api('/api/auth/register', { method: 'POST', body: account() });
    const token = data.token;
    for (const code of ['mr', 'bn', 'bho', 'mai', 'auto']) {
      const res = await api('/api/users/profile', {
        method: 'PATCH',
        token,
        body: { preferredLanguage: code },
      });
      assert.equal(res.status, 200, code);
      assert.equal(res.data.user.preferredLanguage, code);
    }
    const bad = await api('/api/users/profile', {
      method: 'PATCH',
      token,
      body: { preferredLanguage: 'xx' },
    });
    assert.equal(bad.status, 400);
  });
});

describe('the answer language a signed-in question carries', () => {
  async function askAs(preferredLanguage, languageOverride) {
    const stubCalls = stub.calls;
    const { data } = await api('/api/auth/register', {
      method: 'POST',
      body: account(preferredLanguage ? { preferredLanguage } : {}),
    });
    stubCalls.length = 0;
    const res = await api('/api/queries', {
      method: 'POST',
      token: data.token,
      body: { query: 'tomato price', ...(languageOverride ? { languageOverride } : {}) },
    });
    const forwarded = stubCalls.find((call) => call.path === '/agent/query');
    return { status: res.status, override: forwarded?.body.language_override };
  }

  test('an account on auto forwards no override', async () => {
    // Forwarding the stored 'auto' made the AI service reject every signed-in
    // question with a validation error.
    assert.deepEqual(await askAs(undefined), { status: 200, override: null });
  });

  test('a chosen account language is forwarded', async () => {
    assert.deepEqual(await askAs('ta'), { status: 200, override: 'ta' });
  });

  test('an explicit auto in the request beats the account language', async () => {
    assert.deepEqual(await askAs('ta', 'auto'), { status: 200, override: null });
  });
});
