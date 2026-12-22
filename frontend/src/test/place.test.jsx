import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import TodayPrices from '../components/home/TodayPrices.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { QueryProvider } from '../context/QueryContext.jsx';
import { SnackbarProvider } from '../context/SnackbarContext.jsx';
import { resetCatalogCache } from '../hooks/useCatalog.js';
import useWeatherHere, { POSITION_WAIT_MS } from '../hooks/useWeatherHere.js';
import Dashboard from '../pages/Dashboard.jsx';
import HomePage from '../pages/HomePage.jsx';
import * as api from '../services/api.js';

const { CATALOG } = vi.hoisted(() => ({
  CATALOG: {
    crops: [{ commodity: 'Tomato', group: 'vegetable', labels: { en: 'Tomato', hi: 'टमाटर' } }],
    states: [
      { name: 'Telangana', labels: {}, districts: ['Hyderabad', 'Warangal'] },
      { name: 'Bihar', labels: {}, districts: ['Patna'] },
    ],
  },
}));

vi.mock('../services/api.js', () => ({
  tokenStore: { get: vi.fn(() => null), set: vi.fn() },
  me: vi.fn(),
  catalog: vi.fn(() => Promise.resolve(CATALOG)),
  supportedLanguages: vi.fn(() => Promise.resolve({ languages: [] })),
  mandiPrices: vi.fn(),
  todayRates: vi.fn(),
  priceTrend: vi.fn(),
  weatherOutlook: vi.fn(),
  askAgent: vi.fn(),
}));

const outlook = (extra = {}) => ({
  state: 'Telangana',
  district: 'Warangal',
  source: 'open-meteo',
  live: true,
  days: [{ day: '2026-12-09', rainfall_mm: 0, max_temp_c: 29, min_temp_c: 17 }],
  ...extra,
});

const price = (market, district, modal, source) => ({
  state: 'Telangana',
  district,
  market,
  commodity: 'Tomato',
  arrival_date: new Date().toISOString().slice(0, 10),
  min_price: modal - 50,
  max_price: modal + 50,
  modal_price: modal,
  source,
});

function renderWith(element) {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <QueryProvider>
          <SnackbarProvider>{element}</SnackbarProvider>
        </QueryProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

const realGeolocation = navigator.geolocation;
const setGeolocation = (value) =>
  Object.defineProperty(navigator, 'geolocation', { value, configurable: true });

const HOME_WEATHER = { state: 'Telangana', district: 'Warangal', days: 7 };

beforeEach(() => {
  sessionStorage.clear();
  localStorage.clear();
  resetCatalogCache();
  vi.clearAllMocks();
  api.mandiPrices.mockResolvedValue({ records: [] });
  api.todayRates.mockResolvedValue({ state: 'Telangana', district: 'Warangal', rows: [] });
  api.priceTrend.mockResolvedValue({ direction: 'stable', confidence: 0.5 });
  api.weatherOutlook.mockResolvedValue(outlook({ source: 'climatology', live: false }));
});

afterEach(() => setGeolocation(realGeolocation));

// A promise the test settles when it chooses, to put answers in a given order.
function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const POSITION = { coords: { latitude: 17.96812, longitude: 79.59413 } };
const HERE_WEATHER = { lat: 18, lon: 79.6, days: 7 };

// A forecast day `offset` days from today, dated as the forecast dates it.
function dayFromToday(offset, min_temp_c) {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  const day = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0'))
    .join('-');
  return { day, rainfall_mm: 0, max_temp_c: 29, min_temp_c };
}

describe('the weather on the home screen', () => {
  it('shows Warangal when the browser cannot tell where it is', async () => {
    setGeolocation(undefined);
    renderWith(<HomePage />);
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER));
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
    expect(screen.queryByText(/आपकी जगह/)).not.toBeInTheDocument();
  });

  it('shows the weather where the farmer is, sending only a coarse position', async () => {
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockResolvedValue(outlook());
    renderWith(<HomePage />);
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HERE_WEATHER));
    expect(await screen.findByText(/आपकी जगह/)).toBeInTheDocument();
    expect(screen.getByText(/मौसम: वारंगल/)).toBeInTheDocument();
    // The home place's weather was asked for too, as the screen opened.
    expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER);
    expect(api.weatherOutlook).toHaveBeenCalledTimes(2);
  });

  it('falls back to Warangal when the farmer says no', async () => {
    setGeolocation({ getCurrentPosition: (_found, refused) => refused({ code: 1 }) });
    renderWith(<HomePage />);
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER));
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
  });

  it('does not wait on an unanswered permission prompt', async () => {
    setGeolocation({ getCurrentPosition: () => {} });
    renderWith(<HomePage />);
    // Asked for as the screen opens, not after a wait for the prompt.
    expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER);
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
  });

  it('replaces the home weather when the position arrives later', async () => {
    let answer;
    setGeolocation({ getCurrentPosition: (found) => (answer = found) });
    api.weatherOutlook.mockImplementation((params) =>
      Promise.resolve(params.lat ? outlook({ district: 'Hyderabad' }) : outlook()),
    );
    renderWith(<HomePage />);
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
    expect(screen.queryByText(/आपकी जगह/)).not.toBeInTheDocument();

    await act(async () => answer(POSITION));
    expect(await screen.findByText(/मौसम: हैदराबाद/)).toBeInTheDocument();
    expect(screen.getByText(/आपकी जगह/)).toBeInTheDocument();
  });

  it("keeps the position's weather when the home place's arrives after it", async () => {
    const home = deferred();
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockImplementation((params) =>
      params.lat ? Promise.resolve(outlook({ district: 'Hyderabad' })) : home.promise,
    );
    renderWith(<HomePage />);
    expect(await screen.findByText(/मौसम: हैदराबाद/)).toBeInTheDocument();

    await act(async () => home.resolve(outlook()));
    expect(screen.getByText(/मौसम: हैदराबाद/)).toBeInTheDocument();
    expect(screen.getByText(/आपकी जगह/)).toBeInTheDocument();
  });

  it("keeps the home weather when the weather at the position cannot be fetched", async () => {
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockImplementation((params) =>
      params.lat ? Promise.reject(new Error('offline')) : Promise.resolve(outlook()),
    );
    renderWith(<HomePage />);
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HERE_WEATHER));
    expect(screen.queryByText(/आपकी जगह/)).not.toBeInTheDocument();
    expect(screen.queryByText(/मौसम की जानकारी अभी नहीं मिल पाई/)).not.toBeInTheDocument();
  });

  it('says so when no weather can be fetched', async () => {
    setGeolocation(undefined);
    api.weatherOutlook.mockRejectedValue(new Error('offline'));
    renderWith(<HomePage />);
    expect(await screen.findByText(/मौसम की जानकारी अभी नहीं मिल पाई/)).toBeInTheDocument();
  });

  it('waits for the weather at the position before saying the home weather failed', async () => {
    const here = deferred();
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockImplementation((params) =>
      params.lat ? here.promise : Promise.reject(new Error('down')),
    );
    renderWith(<HomePage />);
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HERE_WEATHER));
    expect(screen.queryByText(/मौसम की जानकारी अभी नहीं मिल पाई/)).not.toBeInTheDocument();

    await act(async () => here.resolve(outlook({ district: 'Hyderabad' })));
    expect(await screen.findByText(/मौसम: हैदराबाद/)).toBeInTheDocument();
    expect(screen.queryByText(/मौसम की जानकारी अभी नहीं मिल पाई/)).not.toBeInTheDocument();
  });

  it("calls the service worker's kept copy not live, and starts it from today", async () => {
    setGeolocation(undefined);
    api.weatherOutlook.mockResolvedValue({
      ...outlook({ days: [dayFromToday(-1, 20), dayFromToday(0, 17), dayFromToday(1, 18)] }),
      fromCache: true,
    });
    renderWith(<HomePage />);
    expect(await screen.findByText(/अनुमान, लाइव नहीं/)).toBeInTheDocument();
    // Today's figures, not yesterday's, under "today".
    expect(screen.getByText(/न्यूनतम 17°/)).toBeInTheDocument();
    expect(screen.queryByText(/न्यूनतम 20°/)).not.toBeInTheDocument();
  });

  it('shows no weather from a kept copy whose days are all past', async () => {
    setGeolocation(undefined);
    api.weatherOutlook.mockResolvedValue({
      ...outlook({ days: [dayFromToday(-2, 20), dayFromToday(-1, 19)] }),
      fromCache: true,
    });
    renderWith(<HomePage />);
    expect(await screen.findByText(/मौसम की जानकारी अभी नहीं मिल पाई/)).toBeInTheDocument();
  });
});

// The browser's own answer to "may this site know where I am?".
const setPermission = (query) =>
  Object.defineProperty(navigator, 'permissions', { value: { query }, configurable: true });

describe('the weather once location is allowed', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    setPermission(vi.fn(() => Promise.resolve({ state: 'granted' })));
  });

  afterEach(() => {
    vi.useRealTimers();
    delete navigator.permissions;
  });

  // Every value the card is given, in order.
  function watchWeather() {
    const seen = [];
    const hook = renderHook(() => {
      const value = useWeatherHere({ state: 'Telangana', district: 'Warangal' });
      seen.push(value);
      return value;
    });
    return { ...hook, seen };
  }

  const passTime = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));

  it("asks once, for the position's weather, and never shows the home place first", async () => {
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockResolvedValue(outlook({ district: 'Hyderabad' }));
    const { result, seen } = watchWeather();
    await passTime(POSITION_WAIT_MS * 3);
    expect(result.current).toMatchObject({ status: 'ready', here: true });
    expect(api.weatherOutlook).toHaveBeenCalledTimes(1);
    expect(api.weatherOutlook).toHaveBeenCalledWith(HERE_WEATHER);
    expect(seen.filter((value) => value.weather && !value.here)).toEqual([]);
  });

  it('shows the home place after a short wait for a slow position, then the position', async () => {
    let answer;
    setGeolocation({ getCurrentPosition: (found) => (answer = found) });
    api.weatherOutlook.mockImplementation((params) =>
      Promise.resolve(params.lat ? outlook({ district: 'Hyderabad' }) : outlook()),
    );
    const { result } = watchWeather();
    await passTime(POSITION_WAIT_MS - 1);
    expect(api.weatherOutlook).not.toHaveBeenCalled();

    await passTime(1);
    expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER);
    expect(result.current).toMatchObject({ status: 'ready', here: false });

    await act(async () => answer(POSITION));
    expect(result.current.here).toBe(true);
    expect(result.current.weather.district).toBe('Hyderabad');
  });

  it("shows the home place when the position's weather cannot be fetched", async () => {
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockImplementation((params) =>
      params.lat ? Promise.reject(new Error('down')) : Promise.resolve(outlook()),
    );
    const { result } = watchWeather();
    await passTime();
    expect(api.weatherOutlook).toHaveBeenLastCalledWith(HOME_WEATHER);
    expect(result.current).toMatchObject({ status: 'ready', here: false });
  });

  it('shows the home place at once when the position cannot be found', async () => {
    setGeolocation({ getCurrentPosition: (_found, failed) => failed({ code: 2 }) });
    const { result } = watchWeather();
    await passTime();
    expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER);
    expect(result.current.status).toBe('ready');
  });

  it('says so when neither can be fetched', async () => {
    setGeolocation({ getCurrentPosition: (found) => found(POSITION) });
    api.weatherOutlook.mockRejectedValue(new Error('offline'));
    const { result } = watchWeather();
    await passTime();
    expect(api.weatherOutlook).toHaveBeenCalledTimes(2);
    expect(result.current.status).toBe('failed');
  });
});

describe('the weather before location is allowed', () => {
  afterEach(() => {
    vi.useRealTimers();
    delete navigator.permissions;
  });

  it.each([
    ['the prompt is open', () => Promise.resolve({ state: 'prompt' })],
    ['the farmer said no', () => Promise.resolve({ state: 'denied' })],
    ['the browser cannot say', () => Promise.reject(new TypeError('not supported'))],
  ])('asks for the home place at once when %s', async (_name, query) => {
    vi.useFakeTimers();
    setPermission(query);
    setGeolocation({ getCurrentPosition: () => {} }); // never answered
    const { result } = renderHook(() => useWeatherHere({ state: 'Telangana', district: 'Warangal' }));
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER);
    expect(result.current.status).toBe('ready');
  });
});

describe("today's prices on the home screen", () => {
  const renderPrices = () =>
    render(
      <MemoryRouter>
        <AuthProvider>
          <TodayPrices state="Telangana" district="Warangal" />
        </AuthProvider>
      </MemoryRouter>,
    );

  // A row as the gateway picks it (GET /api/mandis/today).
  const row = (market, district, price, live) => ({ commodity: 'Tomato', price, market, district, live });
  const rates = (...rows) => ({ state: 'Telangana', district: 'Warangal', rows });

  it("lists the district's own mandis first", async () => {
    api.todayRates.mockResolvedValue(rates(row('Narsampet', 'Warangal', 1200, true)));
    renderPrices();
    expect(await screen.findByText('₹1,200')).toBeInTheDocument();
    expect(screen.getByText(/वारंगल की सबसे अच्छी मंडी/)).toBeInTheDocument();
    expect(api.todayRates).toHaveBeenCalledWith({ state: 'Telangana', district: 'Warangal' });
  });

  it("names the state, and the mandi's district, for the state's live price", async () => {
    // The district had no live price today, so the gateway took the state's.
    api.todayRates.mockResolvedValue(rates(row('Bowenpally', 'Hyderabad', 1300, true)));
    renderPrices();
    expect(await screen.findByText('₹1,300')).toBeInTheDocument();
    expect(screen.getByText(/Bowenpally, Hyderabad/)).toBeInTheDocument();
    expect(screen.getByText(/तेलंगाना की सबसे अच्छी मंडी/)).toBeInTheDocument();
    expect(screen.queryByText('संदर्भ डेटा')).not.toBeInTheDocument();
  });

  it("keeps the district's reference figures when nothing is live anywhere", async () => {
    api.todayRates.mockResolvedValue(rates(row('Warangal', 'Warangal', 1100, false)));
    renderPrices();
    expect(await screen.findByText('₹1,100')).toBeInTheDocument();
    expect(screen.getByText(/वारंगल की सबसे अच्छी मंडी/)).toBeInTheDocument();
    expect(screen.getByText('संदर्भ डेटा')).toBeInTheDocument();
  });

  it('asks again for another place, not from the last place\'s copy', async () => {
    api.todayRates.mockResolvedValue(rates(row('Narsampet', 'Warangal', 1200, true)));
    const first = renderPrices();
    expect(await screen.findByText('₹1,200')).toBeInTheDocument();
    first.unmount();

    api.todayRates.mockResolvedValue({
      state: 'Telangana',
      district: 'Hyderabad',
      rows: [row('Bowenpally', 'Hyderabad', 1300, true)],
    });
    render(
      <MemoryRouter>
        <AuthProvider>
          <TodayPrices state="Telangana" district="Hyderabad" />
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByText('₹1,300')).toBeInTheDocument();
    expect(api.todayRates).toHaveBeenLastCalledWith({ state: 'Telangana', district: 'Hyderabad' });
  });
});

describe('the price board', () => {
  it("opens on the farmer's district", async () => {
    api.mandiPrices.mockResolvedValue({ records: [price('Narsampet', 'Warangal', 1200, 'agmarknet')] });
    renderWith(<Dashboard />);
    await waitFor(() =>
      expect(api.mandiPrices).toHaveBeenCalledWith({
        crop: 'Tomato',
        state: 'Telangana',
        district: 'Warangal',
        limit: 24,
      }),
    );
    expect((await screen.findAllByText('Narsampet')).length).toBeGreaterThan(0);
    expect(screen.queryByRole('note')).not.toBeInTheDocument();
  });

  it('shows the whole state, and says so, when the district has no live price today', async () => {
    api.mandiPrices.mockImplementation(({ district }) =>
      Promise.resolve({
        records: district
          ? [price('Warangal', 'Warangal', 1100, 'sample')]
          : [price('Bowenpally', 'Hyderabad', 1300, 'agmarknet')],
      }),
    );
    renderWith(<Dashboard />);
    expect(await screen.findByRole('note')).toHaveTextContent(
      'No live Tomato price from Warangal today',
    );
    expect(screen.getAllByText('Bowenpally').length).toBeGreaterThan(0);
  });
});

describe('questions to the assistant', () => {
  it('carry the home place, for a question that names none', async () => {
    api.askAgent.mockResolvedValue({ answer_mode: 'market', english_answer: 'ok' });
    let ask;
    const { useQuery } = await import('../context/QueryContext.jsx');
    function Grab() {
      ask = useQuery().ask;
      return null;
    }
    renderWith(<Grab />);
    await ask('tomato price');
    expect(api.askAgent.mock.calls[0][0]).toMatchObject({
      query: 'tomato price',
      home: { state: 'Telangana', district: 'Warangal' },
    });
  });
});
