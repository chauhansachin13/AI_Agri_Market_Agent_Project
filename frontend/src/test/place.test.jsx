import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import TodayPrices from '../components/home/TodayPrices.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { QueryProvider } from '../context/QueryContext.jsx';
import { SnackbarProvider } from '../context/SnackbarContext.jsx';
import { resetCatalogCache } from '../hooks/useCatalog.js';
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
  api.priceTrend.mockResolvedValue({ direction: 'stable', confidence: 0.5 });
  api.weatherOutlook.mockResolvedValue(outlook({ source: 'climatology', live: false }));
});

afterEach(() => setGeolocation(realGeolocation));

describe('the weather on the home screen', () => {
  it('shows Warangal when the browser cannot tell where it is', async () => {
    setGeolocation(undefined);
    renderWith(<HomePage />);
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER));
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
    expect(screen.queryByText(/आपकी जगह/)).not.toBeInTheDocument();
  });

  it('shows the weather where the farmer is, sending only a coarse position', async () => {
    setGeolocation({
      getCurrentPosition: (found) => found({ coords: { latitude: 17.96812, longitude: 79.59413 } }),
    });
    api.weatherOutlook.mockResolvedValue(outlook());
    renderWith(<HomePage />);
    await waitFor(() =>
      expect(api.weatherOutlook).toHaveBeenCalledWith({ lat: 18, lon: 79.6, days: 7 }),
    );
    expect(await screen.findByText(/आपकी जगह/)).toBeInTheDocument();
    expect(screen.getByText(/मौसम: वारंगल/)).toBeInTheDocument();
    expect(api.weatherOutlook).toHaveBeenCalledTimes(1);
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
    await waitFor(() => expect(api.weatherOutlook).toHaveBeenCalledWith(HOME_WEATHER), {
      timeout: 3000,
    });
    expect(await screen.findByText(/मौसम: वारंगल/)).toBeInTheDocument();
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

  it("lists the district's own mandis first", async () => {
    api.mandiPrices.mockImplementation(({ crop, district }) =>
      Promise.resolve({
        records:
          crop === 'Tomato' && district === 'Warangal'
            ? [price('Narsampet', 'Warangal', 1200, 'agmarknet')]
            : [],
      }),
    );
    renderPrices();
    expect(await screen.findByText('₹1,200')).toBeInTheDocument();
    expect(screen.getByText(/वारंगल की सबसे अच्छी मंडी/)).toBeInTheDocument();
  });

  it("takes the state's live price when the district has none today", async () => {
    api.mandiPrices.mockImplementation(({ crop, district }) => {
      if (crop !== 'Tomato') return Promise.resolve({ records: [] });
      return Promise.resolve({
        records: district
          ? [price('Warangal', 'Warangal', 1100, 'sample')]
          : [
              price('Bowenpally', 'Hyderabad', 1300, 'agmarknet'),
              price('Gudimalkapur', 'Hyderabad', 1250, 'agmarknet'),
            ],
      });
    });
    renderPrices();
    expect(await screen.findByText('₹1,300')).toBeInTheDocument();
    expect(screen.getByText(/Bowenpally, Hyderabad/)).toBeInTheDocument();
    expect(screen.getByText(/तेलंगाना की सबसे अच्छी मंडी/)).toBeInTheDocument();
    expect(screen.queryByText('संदर्भ डेटा')).not.toBeInTheDocument();
  });

  it("keeps the district's reference figures when nothing is live anywhere", async () => {
    api.mandiPrices.mockImplementation(({ crop, district }) => {
      if (crop !== 'Tomato') return Promise.resolve({ records: [] });
      return Promise.resolve({
        records: district
          ? [price('Warangal', 'Warangal', 1100, 'sample')]
          : [price('Bowenpally', 'Hyderabad', 1300, 'sample')],
      });
    });
    renderPrices();
    expect(await screen.findByText('₹1,100')).toBeInTheDocument();
    expect(screen.getByText(/वारंगल की सबसे अच्छी मंडी/)).toBeInTheDocument();
    expect(screen.getByText('संदर्भ डेटा')).toBeInTheDocument();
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
