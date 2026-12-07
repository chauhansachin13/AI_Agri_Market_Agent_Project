import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import MandiRow from '../components/MandiRow.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { QueryProvider } from '../context/QueryContext.jsx';
import { resetCatalogCache } from '../hooks/useCatalog.js';
import AlertsPage from '../pages/AlertsPage.jsx';
import Dashboard from '../pages/Dashboard.jsx';
import MarketplacePage from '../pages/MarketplacePage.jsx';
import PricePage from '../pages/PricePage.jsx';
import * as api from '../services/api.js';

const { CATALOG } = vi.hoisted(() => ({
  CATALOG: {
    crops: [
      { commodity: 'Tomato', group: 'vegetable', labels: { en: 'Tomato', hi: 'टमाटर' } },
      { commodity: 'Onion', group: 'vegetable', labels: { en: 'Onion', hi: 'प्याज' } },
      { commodity: 'Wheat', group: 'cereal', labels: { en: 'Wheat', hi: 'गेहूं' } },
    ],
    states: [{ name: 'Bihar', labels: {}, districts: ['Patna', 'Bhagalpur'] }],
  },
}));

vi.mock('../services/api.js', () => ({
  tokenStore: { get: vi.fn(() => null), set: vi.fn() },
  me: vi.fn(),
  catalog: vi.fn(() => Promise.resolve(CATALOG)),
  mandiPrices: vi.fn(),
  priceTrend: vi.fn(),
  priceSeries: vi.fn(),
  priceForecast: vi.fn(),
  weatherOutlook: vi.fn(),
  listListings: vi.fn(),
  getListing: vi.fn(),
  listAlerts: vi.fn(),
}));

const today = new Date().toISOString().slice(0, 10);

const record = (market, modal, extra = {}) => ({
  state: 'Bihar',
  district: 'Patna',
  market,
  commodity: 'Tomato',
  arrival_date: today,
  min_price: modal - 50,
  max_price: modal + 50,
  modal_price: modal,
  source: 'agmarknet',
  ...extra,
});

function renderAt(path, element) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        {/* The pages offer questions to the assistant, so they live in its context. */}
        <QueryProvider>
          <Routes>
            <Route path={path.split('?')[0]} element={element} />
          </Routes>
        </QueryProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

function signIn() {
  api.tokenStore.get.mockReturnValue('token');
  api.me.mockResolvedValue({
    user: { id: 'farmer-1', name: 'Test', location: { state: 'Bihar', district: 'Patna' } },
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  resetCatalogCache();
  localStorage.clear();
  api.tokenStore.get.mockReturnValue(null);
});

describe('MandiRow', () => {
  const renderRow = (props) =>
    render(
      <MemoryRouter>
        <ul>
          <MandiRow rank={1} {...props} />
        </ul>
      </MemoryRouter>,
    );

  it('shows the mandi, its range and its price per quintal and per kilo', () => {
    renderRow({ record: record('Patna City', 1210) });
    expect(screen.getByText('Patna City')).toBeInTheDocument();
    expect(screen.getByTestId('mandi-row')).toHaveTextContent('Patna · ₹1,160–1,260');
    expect(screen.getByText('₹1,210')).toBeInTheDocument();
    expect(screen.getByText('₹12.10/किलो')).toBeInTheDocument();
  });

  it('marks the best price', () => {
    renderRow({ record: record('Patna City', 1210), best: true });
    expect(screen.getByText(/Best price/)).toBeInTheDocument();
  });

  it('flags a report that is several days old', () => {
    renderRow({ record: record('Patna City', 1210, { arrival_date: '2020-01-01' }) });
    expect(screen.getByText(/days old/)).toBeInTheDocument();
  });

  it("opens that crop's trend for that place", () => {
    renderRow({ record: record('Patna City', 1210) });
    expect(screen.getByRole('link')).toHaveAttribute(
      'href',
      '/prices?crop=Tomato&state=Bihar&district=Patna',
    );
  });
});

describe('the price board', () => {
  beforeEach(() => {
    api.priceTrend.mockResolvedValue({ direction: 'downward', confidence: 0.5 });
  });

  it('lists every mandi with the highest price first', async () => {
    api.mandiPrices.mockResolvedValue({
      records: [
        record('Danapur', 1209),
        record('Patna City', 1210),
        record('Kahalgaon', 1158, { district: 'Bhagalpur' }),
      ],
    });
    renderAt('/dashboard?crop=Tomato', <Dashboard />);

    const rows = await screen.findAllByTestId('mandi-row');
    expect(rows.map((row) => row.querySelector('[title]').textContent)).toEqual([
      'Patna City',
      'Danapur',
      'Kahalgaon',
    ]);
    expect(within(rows[0]).getByText(/Best price/)).toBeInTheDocument();
    expect(within(rows[1]).queryByText(/Best price/)).not.toBeInTheDocument();
    expect(await screen.findByText(/Falling/)).toBeInTheDocument();
    expect(screen.queryByText('संदर्भ डेटा')).not.toBeInTheDocument();
  });

  it('says when the prices are reference data, not live', async () => {
    api.mandiPrices.mockResolvedValue({ records: [record('Patna City', 1210, { source: 'reference' })] });
    renderAt('/dashboard', <Dashboard />);
    expect(await screen.findByText('संदर्भ डेटा')).toBeInTheDocument();
  });

  it('reloads as soon as another crop is chosen, with no button to press', async () => {
    api.mandiPrices.mockResolvedValue({ records: [record('Patna City', 1210)] });
    renderAt('/dashboard', <Dashboard />);
    await screen.findAllByTestId('mandi-row');

    fireEvent.change(screen.getByLabelText(/Crop · फसल/), { target: { value: 'Onion' } });
    await waitFor(() =>
      expect(api.mandiPrices).toHaveBeenLastCalledWith(expect.objectContaining({ crop: 'Onion' })),
    );
  });

  it('offers to try again when the prices cannot be loaded', async () => {
    api.mandiPrices.mockRejectedValueOnce(new Error('Network Error'));
    renderAt('/dashboard', <Dashboard />);
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Could not load prices');

    api.mandiPrices.mockResolvedValue({ records: [record('Patna City', 1210)] });
    fireEvent.click(within(alert).getByRole('button', { name: /Try again/ }));
    expect(await screen.findAllByTestId('mandi-row')).toHaveLength(1);
  });
});

describe('the trends page', () => {
  beforeEach(() => {
    api.priceSeries.mockResolvedValue({
      points: [
        { date: '2026-11-29', modal_price: 1200 },
        { date: '2026-11-30', modal_price: 1210 },
      ],
    });
    api.priceTrend.mockResolvedValue({
      direction: 'downward',
      confidence: 0.51,
      samples: 45,
      ema_7: 1196,
      ema_14: 1199,
      ema_30: 1227,
      volatility: 0.0134,
    });
    api.priceForecast.mockResolvedValue({
      model_name: 'ridge-ar',
      horizon_days: 7,
      expected_change_pct: -2.8,
      mape: 1.5,
      baseline_mape: 3.8,
      beats_baseline: true,
      trained_on: 90,
      points: [
        { horizon: 1, value: 1205, lower: 1180, upper: 1230 },
        { horizon: 7, value: 1176, lower: 1100, upper: 1250 },
      ],
      notes: [],
    });
    api.weatherOutlook.mockRejectedValue(new Error('offline'));
  });

  it('opens with a summary: the price, its direction, a week ahead and how sure', async () => {
    renderAt('/prices?crop=Tomato&state=Bihar&district=Patna', <PricePage />);

    const summary = await screen.findByTestId('price-summary');
    expect(within(summary).getByText('₹1,210')).toBeInTheDocument();
    expect(within(summary).getByText(/Falling/)).toBeInTheDocument();
    expect(within(summary).getByText('Moderate')).toBeInTheDocument();
    expect(await within(summary).findByTestId('summary-ahead')).toHaveTextContent('₹1,176');
    expect(api.priceSeries).toHaveBeenCalledWith(
      expect.objectContaining({ crop: 'Tomato', state: 'Bihar', district: 'Patna', days: 45 }),
    );
  });

  it('switches how far back the chart goes with one tap', async () => {
    renderAt('/prices?crop=Tomato&state=Bihar&district=Patna', <PricePage />);
    await screen.findByTestId('price-summary');

    const threeMonths = screen.getByRole('button', { name: /3 months/ });
    expect(threeMonths).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(threeMonths);
    expect(threeMonths).toHaveAttribute('aria-pressed', 'true');
    await waitFor(() =>
      expect(api.priceSeries).toHaveBeenLastCalledWith(expect.objectContaining({ days: 90 })),
    );
  });
});

describe('the market', () => {
  const listing = {
    _id: 'lot-1',
    crop: 'Wheat',
    grade: 'FAQ',
    status: 'open',
    farmer: 'farmer-2',
    quantityQuintal: 40,
    askPricePerQuintal: 2450,
    mandiReferencePrice: 2500,
    location: { district: 'Patna', state: 'Bihar' },
  };

  beforeEach(() => {
    api.listListings.mockResolvedValue({ listings: [listing] });
    api.getListing.mockResolvedValue({
      listing,
      offers: [{ _id: 'offer-1', pricePerQuintal: 2400, quantityQuintal: 40, status: 'pending', buyer: 'b' }],
    });
  });

  it('lets a visitor browse, and asks them to sign in only to sell or offer', async () => {
    renderAt('/market', <MarketplacePage />);
    expect(await screen.findByTestId('sign-in-prompt')).toBeInTheDocument();

    const card = await screen.findByTestId('listing-card');
    expect(card).toHaveTextContent('Wheat · गेहूं');
    expect(card).toHaveTextContent('₹2,450');
    expect(card).toHaveTextContent('2% below mandi');
  });

  it('opens a lot in a sheet with its offers, and Escape closes it', async () => {
    renderAt('/market', <MarketplacePage />);
    fireEvent.click(await screen.findByTestId('listing-card'));

    const sheet = await screen.findByRole('dialog');
    expect(within(sheet).getByText('₹2,400/qtl')).toBeInTheDocument();
    expect(within(sheet).getByText(/Waiting/)).toBeInTheDocument();
    expect(within(sheet).getByRole('link', { name: /Sign in to make an offer/ })).toBeInTheDocument();

    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('shows a signed-in farmer one button to sell, which opens the form', async () => {
    signIn();
    renderAt('/market', <MarketplacePage />);
    fireEvent.click(await screen.findByRole('button', { name: /Sell your crop/ }));
    expect(screen.getByRole('button', { name: /List it/ })).toBeInTheDocument();
    expect(screen.queryByTestId('sign-in-prompt')).not.toBeInTheDocument();
  });
});

describe('price alerts', () => {
  it('shows a visitor what alerts do and how to sign in', async () => {
    renderAt('/alerts', <AlertsPage />);
    const prompt = await screen.findByTestId('sign-in-prompt');
    expect(within(prompt).getByRole('link', { name: /^Sign in/ })).toHaveAttribute('href', '/login');
    expect(within(prompt).getByRole('link', { name: /Create an account/ })).toBeInTheDocument();
  });

  it('lists alerts in plain words and picks the direction with a tap', async () => {
    signIn();
    api.listAlerts.mockResolvedValue({
      alerts: [
        {
          id: 'alert-1',
          crop: 'Wheat',
          direction: 'below',
          targetPrice: 2200,
          status: 'triggered',
          district: 'Patna',
          state: 'Bihar',
          lastSeenPrice: 2150,
        },
      ],
    });
    renderAt('/alerts', <AlertsPage />);

    const row = await screen.findByTestId('alert-row');
    expect(within(row).getByText('Wheat · गेहूं')).toBeInTheDocument();
    expect(within(row).getByText('₹2,200')).toBeInTheDocument();
    expect(within(row).getByText(/Price reached/)).toBeInTheDocument();

    const below = screen.getByRole('radio', { name: /At or below/ });
    expect(below).not.toBeChecked();
    fireEvent.click(below);
    expect(below).toBeChecked();
  });
});
