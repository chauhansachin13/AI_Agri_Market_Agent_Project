import { act, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { adviceFrom } from '../components/home/FarmingAdvice.jsx';
import TodayPrices from '../components/home/TodayPrices.jsx';
import { condition } from '../components/home/WeatherHero.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { resetCatalogCache } from '../hooks/useCatalog.js';
import * as api from '../services/api.js';

vi.mock('../services/api.js', () => ({
  tokenStore: { get: () => null, set: () => {} },
  me: vi.fn(),
  catalog: () =>
    Promise.resolve({
      crops: [{ commodity: 'Onion', group: 'vegetable', labels: { en: 'Onion', hi: 'प्याज' } }],
      states: [],
    }),
  todayRates: vi.fn(),
}));

const day = (rainfall_mm, max_temp_c = 30) => ({ day: '2026-12-01', rainfall_mm, max_temp_c, min_temp_c: 18 });

describe('farming advice from the weather', () => {
  it('calls dry days good for spraying, harvesting and the mandi', () => {
    const advice = adviceFrom([day(0), day(0), day(1)]);
    expect(advice.dry).toBe(true);
    expect(advice.tasks.map((task) => task.status)).toEqual(['अच्छा', 'अच्छा', 'ठीक']);
  });

  it('says to wait with spraying and drying when rain is coming', () => {
    const advice = adviceFrom([day(0), day(12), day(3)]);
    expect(advice.dry).toBe(false);
    expect(advice.message).toContain('15 मिमी');
    expect(advice.tasks.map((task) => task.status)).toEqual(['रुकें', 'रुकें', 'ठीक']);
  });

  it('keeps produce at home in heavy rain', () => {
    const advice = adviceFrom([day(80), day(0), day(0)]);
    expect(advice.tasks[2].status).toBe('रुकें');
    expect(advice.message).toContain('मंडी न ले जाएँ');
  });

  it('moves spraying to the cool of the day in a heat wave', () => {
    const advice = adviceFrom([day(0, 42), day(0, 41), day(0, 39)]);
    expect(advice.tasks[0].status).toBe('सुबह-शाम');
  });

  it('says nothing without a forecast', () => {
    expect(adviceFrom([])).toBeNull();
    expect(adviceFrom(undefined)).toBeNull();
  });

  it('names the day from its own figures', () => {
    expect(condition(day(6)).hi).toBe('बारिश के आसार');
    expect(condition(day(0, 39)).hi).toBe('तेज़ धूप');
    expect(condition(day(0)).hi).toBe('साफ़ मौसम');
  });
});

describe('TodayPrices', () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    resetCatalogCache();
    api.todayRates.mockReset();
  });

  const renderPrices = () =>
    render(
      <MemoryRouter>
        <AuthProvider>
          <TodayPrices state="Bihar" />
        </AuthProvider>
      </MemoryRouter>,
    );

  const onion = (extra = {}) => ({
    commodity: 'Onion',
    price: 1470,
    market: 'Sahebganj',
    district: 'Patna',
    live: false,
    ...extra,
  });

  it('lists the best rate per crop with its price per kilo', async () => {
    api.todayRates.mockResolvedValue({ state: 'Bihar', district: null, rows: [onion()] });
    renderPrices();
    expect(await screen.findByText('₹1,470')).toBeInTheDocument();
    expect(screen.getByText('₹14.70/किलो')).toBeInTheDocument();
    expect(screen.getByText(/Sahebganj/)).toBeInTheDocument();
    // Offline figures say so.
    expect(screen.getByText('संदर्भ डेटा')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /प्याज/ })).toHaveAttribute('href', '/dashboard?crop=Onion');
  });

  it('asks the gateway once for every crop, not once per crop', async () => {
    api.todayRates.mockResolvedValue({
      state: 'Bihar',
      district: null,
      rows: [onion(), onion({ commodity: 'Potato', price: 900, market: 'Biharsharif' })],
    });
    renderPrices();
    expect(await screen.findByText('₹900')).toBeInTheDocument();
    expect(api.todayRates).toHaveBeenCalledTimes(1);
    expect(api.todayRates).toHaveBeenCalledWith({ state: 'Bihar', district: null });
  });

  it('shows a partial answer but asks again on the next visit', async () => {
    api.todayRates.mockResolvedValue({ state: 'Bihar', district: null, rows: [onion()], partial: true });
    renderPrices();
    expect(await screen.findByText('₹1,470')).toBeInTheDocument();
    expect(sessionStorage.getItem('agri.todayRates')).toBeNull();
  });

  it('shows nothing rather than a made-up rate when prices cannot be fetched', async () => {
    api.todayRates.mockRejectedValue(new Error('offline'));
    const { container } = renderPrices();
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(container).toBeEmptyDOMElement();
  });

  it('shows nothing when no crop has a price today', async () => {
    api.todayRates.mockResolvedValue({ state: 'Bihar', district: null, rows: [] });
    const { container } = renderPrices();
    await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
    expect(container).toBeEmptyDOMElement();
  });

  it('does not call live figures reference data', async () => {
    api.todayRates.mockResolvedValue({ state: 'Bihar', district: null, rows: [onion({ live: true })] });
    renderPrices();
    expect((await screen.findAllByText('₹1,470')).length).toBeGreaterThan(0);
    expect(screen.queryByText('संदर्भ डेटा')).not.toBeInTheDocument();
  });

  it("calls the service worker's kept copy reference data, and asks again next time", async () => {
    api.todayRates.mockResolvedValue({
      state: 'Bihar',
      district: null,
      rows: [onion({ live: true })],
      fromCache: true,
    });
    const first = renderPrices();
    expect(await screen.findByText('₹1,470')).toBeInTheDocument();
    // Live when it was kept, but it may be days old now.
    expect(screen.getByText('संदर्भ डेटा')).toBeInTheDocument();
    first.unmount();

    api.todayRates.mockResolvedValue({ state: 'Bihar', district: null, rows: [onion({ live: true, price: 1500 })] });
    renderPrices();
    expect(await screen.findByText('₹1,500')).toBeInTheDocument();
    expect(screen.queryByText('संदर्भ डेटा')).not.toBeInTheDocument();
    expect(api.todayRates).toHaveBeenCalledTimes(2);
  });

  it('keeps the rates for this tab, so opening home again asks for nothing', async () => {
    api.todayRates.mockResolvedValue({ state: 'Bihar', district: null, rows: [onion()] });
    const first = renderPrices();
    expect(await screen.findByText('₹1,470')).toBeInTheDocument();
    first.unmount();

    renderPrices();
    // Straight from the tab's copy: no skeleton, no second request.
    expect(screen.getByText('₹1,470')).toBeInTheDocument();
    expect(api.todayRates).toHaveBeenCalledTimes(1);
  });
});
