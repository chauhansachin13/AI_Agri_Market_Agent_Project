import { render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

// The real API layer, with axios's network step replaced: each test gets a
// fresh module, so nothing one test fetched is shared with the next.
async function freshApi(answer, headers = {}) {
  vi.resetModules();
  const api = await import('../services/api.js');
  const requests = [];
  api.default.defaults.adapter = async (config) => {
    requests.push(config);
    const data = await answer(config);
    return { data, status: 200, statusText: 'OK', headers, config };
  };
  return { api, requests };
}

const LANGUAGES = {
  languages: [
    { code: 'en', name: 'English', english_name: 'English' },
    { code: 'hi', name: 'हिंदी', english_name: 'Hindi' },
  ],
};

afterEach(() => {
  localStorage.clear();
});

describe("today's rates", () => {
  it('are one request to the gateway, for the state and district', async () => {
    const { api, requests } = await freshApi(() => ({ state: 'Telangana', district: 'Warangal', rows: [] }));
    const result = await api.todayRates({ state: 'Telangana', district: 'Warangal' });
    expect(result.rows).toEqual([]);
    expect(requests).toHaveLength(1);
    expect(requests[0].url).toBe('/mandis/today');
    expect(requests[0].params).toEqual({ state: 'Telangana', district: 'Warangal' });
  });

  it('are marked partial when the gateway says not to keep them', async () => {
    const { api } = await freshApi(() => ({ state: 'Telangana', rows: [] }), { 'Cache-Control': 'no-store' });
    expect(await api.todayRates({ state: 'Telangana' })).toEqual({ state: 'Telangana', rows: [], partial: true });
  });

  it('leave the district out when there is none, and name no crops', async () => {
    const { api, requests } = await freshApi(() => ({ state: 'Bihar', district: null, rows: [] }));
    await api.todayRates({ state: 'Bihar', district: null });
    expect(requests[0].params).toEqual({ state: 'Bihar', district: undefined });
    expect(api.default.getUri(requests[0])).toBe('/api/mandis/today?state=Bihar');
  });
});

describe('a copy the service worker kept', () => {
  const calls = [
    ["today's rates", (api) => api.todayRates({ state: 'Telangana', district: 'Warangal' })],
    ['the weather', (api) => api.weatherOutlook({ state: 'Telangana', district: 'Warangal', days: 7 })],
  ];

  it.each(calls)('is marked, for %s', async (_name, call) => {
    const { api } = await freshApi(() => ({ state: 'Telangana', rows: [] }), { 'X-From-Cache': 'true' });
    expect(await call(api)).toEqual({ state: 'Telangana', rows: [], fromCache: true });
  });

  it.each(calls)('is not claimed for a fresh answer, for %s', async (_name, call) => {
    const { api } = await freshApi(() => ({ state: 'Telangana', rows: [] }));
    expect(await call(api)).toEqual({ state: 'Telangana', rows: [] });
  });
});

describe('the language list', () => {
  it('is fetched once however many pickers ask for it', async () => {
    const { api, requests } = await freshApi(() => LANGUAGES);
    const [first, second] = await Promise.all([api.supportedLanguages(), api.supportedLanguages()]);
    expect(await api.supportedLanguages()).toBe(first);
    expect(second).toBe(first);
    expect(requests).toHaveLength(1);
    expect(requests[0].url).toBe('/queries/languages');
  });

  it('is asked for again after a failure', async () => {
    let fail = true;
    const { api, requests } = await freshApi(() => {
      if (fail) throw Object.assign(new Error('Network Error'), { config: {} });
      return LANGUAGES;
    });
    await expect(api.supportedLanguages()).rejects.toThrow('Network Error');
    fail = false;
    expect(await api.supportedLanguages()).toEqual(LANGUAGES);
    expect(requests).toHaveLength(2);
  });

  it("is one request when both bars' pickers are on screen, and both show it", async () => {
    const { requests } = await freshApi(() => LANGUAGES);
    // Imported after the fresh API module, so they share it.
    const { AuthProvider } = await import('../context/AuthContext.jsx');
    const { default: LanguageSwitcher } = await import('../components/LanguageSwitcher.jsx');
    render(
      <AuthProvider>
        <LanguageSwitcher compact tone="dark" />
        <LanguageSwitcher compact />
        <LanguageSwitcher />
      </AuthProvider>,
    );
    const pickers = screen.getAllByTestId('language-switcher');
    expect(pickers).toHaveLength(3);
    for (const picker of pickers) {
      // The service's list (English first, two languages), not the bundled one.
      await vi.waitFor(() => {
        const options = within(picker).getAllByRole('option');
        expect(options).toHaveLength(3);
        expect(options[1]).toHaveTextContent('English');
      });
    }
    expect(requests.filter((config) => config.url === '/queries/languages')).toHaveLength(1);
  });
});
