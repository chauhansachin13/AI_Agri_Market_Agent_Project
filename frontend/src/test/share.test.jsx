import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import ShareButton from '../components/ShareButton.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { QueryProvider } from '../context/QueryContext.jsx';
import { SnackbarProvider } from '../context/SnackbarContext.jsx';
import { questionsAbout } from '../data/askAbout.js';
import { resetCatalogCache } from '../hooks/useCatalog.js';
import AlertsPage from '../pages/AlertsPage.jsx';
import Dashboard from '../pages/Dashboard.jsx';
import PricePage from '../pages/PricePage.jsx';
import * as api from '../services/api.js';
import { priceBoardText, shareText } from '../services/share.js';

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
  supportedLanguages: vi.fn(() => Promise.resolve({ languages: [] })),
  mandiPrices: vi.fn(),
  priceTrend: vi.fn(),
  priceSeries: vi.fn(),
  priceForecast: vi.fn(),
  weatherOutlook: vi.fn(),
  listAlerts: vi.fn(),
  askAgent: vi.fn(),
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

function Where() {
  const location = useLocation();
  return <p data-testid="where">{`${location.pathname}${location.search}`}</p>;
}

function renderAt(path, element) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <QueryProvider>
          <SnackbarProvider>
            <Routes>
              <Route path={path.split('?')[0]} element={element} />
              <Route path="/chat" element={<Where />} />
            </Routes>
          </SnackbarProvider>
        </QueryProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

// jsdom has neither a share sheet nor a clipboard; each test gives it what
// the device under test would have.
function device({ share, clipboard } = {}) {
  if (share) Object.defineProperty(navigator, 'share', { value: share, configurable: true });
  else delete navigator.share;
  Object.defineProperty(navigator, 'clipboard', {
    value: clipboard ? { writeText: clipboard } : undefined,
    configurable: true,
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  resetCatalogCache();
  localStorage.clear();
  api.tokenStore.get.mockReturnValue(null);
  api.askAgent.mockResolvedValue({ answer: 'ठीक है', answer_language: 'hi' });
});

afterEach(() => device());

describe('a price board as a message', () => {
  it('names the crop and place, then the best five mandis with the source', () => {
    const records = [
      record('Danapur', 1209),
      record('Patna City', 1210),
      record('Kahalgaon', 1158, { district: 'Bhagalpur' }),
      record('Hilsa', 1100),
      record('Tekari', 1090),
      record('Gaya', 1080),
    ];
    const text = priceBoardText({
      crop: 'Tomato',
      cropHi: 'टमाटर',
      state: 'Bihar',
      district: 'Patna',
      records,
      live: true,
    });
    const lines = text.split('\n');
    expect(lines[0]).toBe('Tomato · टमाटर — Patna, Bihar');
    expect(lines[1]).toMatch(/^मंडी भाव · Mandi prices · /);
    expect(lines[3]).toBe('1. Patna City (Patna): ₹1,210/qtl · ₹12.10/kg');
    expect(lines[4]).toMatch(/^2\. Danapur/);
    expect(text).not.toContain('Gaya'); // only the best five
    expect(lines[lines.length - 1]).toBe('Source: Agmarknet, via Agri Market AI');
    expect(priceBoardText({ crop: 'Tomato', state: 'Bihar', records, live: false })).toContain(
      'Reference data (not live)',
    );
  });
});

describe('sharing', () => {
  it('uses the share sheet where there is one', async () => {
    const share = vi.fn().mockResolvedValue();
    device({ share, clipboard: vi.fn() });
    expect(await shareText({ title: 'Prices', text: 'hello' })).toBe('shared');
    expect(share).toHaveBeenCalledWith({ title: 'Prices', text: 'hello' });
    expect(navigator.clipboard.writeText).not.toHaveBeenCalled();
  });

  it('does nothing more when the sheet is closed', async () => {
    const abort = Object.assign(new Error('closed'), { name: 'AbortError' });
    device({ share: vi.fn().mockRejectedValue(abort), clipboard: vi.fn() });
    expect(await shareText({ text: 'hello' })).toBe('cancelled');
    expect(navigator.clipboard.writeText).not.toHaveBeenCalled();
  });

  it('copies where there is no sheet, and says when neither works', async () => {
    const clipboard = vi.fn().mockResolvedValue();
    device({ clipboard });
    expect(await shareText({ text: 'hello' })).toBe('copied');
    expect(clipboard).toHaveBeenCalledWith('hello');

    device();
    expect(await shareText({ text: 'hello' })).toBe('failed');
  });

  it('the button copies and says so', async () => {
    const clipboard = vi.fn().mockResolvedValue();
    device({ clipboard });
    render(
      <SnackbarProvider>
        <ShareButton text="Tomato ₹1,210" />
      </SnackbarProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: /Share · साझा करें/ }));
    await waitFor(() => expect(clipboard).toHaveBeenCalledWith('Tomato ₹1,210'));
    expect(await screen.findByRole('status')).toHaveTextContent(/Copied/);
  });
});

describe('the questions under a price', () => {
  it('are worded in Hindi unless English is chosen', () => {
    expect(questionsAbout({ crop: 'Tomato', cropHi: 'टमाटर', place: 'Patna' })[0]).toBe(
      'Patna में टमाटर अभी बेचें या रुकें?',
    );
    expect(
      questionsAbout({ crop: 'Tomato', cropHi: 'टमाटर', place: 'Patna', language: 'en' })[0],
    ).toBe('Should I sell Tomato in Patna now or wait?');
    expect(questionsAbout({ crop: 'Tomato', place: 'Patna', language: 'mr' })).toHaveLength(4);
  });
});

describe('the price board', () => {
  beforeEach(() => {
    api.priceTrend.mockResolvedValue({ direction: 'downward', confidence: 0.5 });
    api.mandiPrices.mockResolvedValue({ records: [record('Danapur', 1209), record('Patna City', 1210)] });
  });

  it('offers an alert for the crop, a share and the next questions', async () => {
    renderAt('/dashboard?crop=Tomato', <Dashboard />);
    await screen.findAllByTestId('mandi-row');

    expect(screen.getByRole('link', { name: /Alert/ })).toHaveAttribute('href', '/alerts?crop=Tomato');
    expect(screen.getByTestId('share')).toBeInTheDocument();
    const chips = within(screen.getByTestId('ask-chips')).getAllByRole('button');
    expect(chips.map((chip) => chip.textContent)).toEqual([
      'Warangal में टमाटर अभी बेचें या रुकें?',
      'Warangal के पास टमाटर का सबसे अच्छा भाव किस मंडी में है?',
      'अगले हफ्ते Warangal में टमाटर का भाव बढ़ेगा या घटेगा?',
      'टमाटर का MSP कितना है?',
    ]);
  });

  it('asks the assistant and opens the chat when a question is tapped', async () => {
    renderAt('/dashboard?crop=Tomato', <Dashboard />);
    await screen.findAllByTestId('mandi-row');

    fireEvent.click(within(screen.getByTestId('ask-chips')).getAllByRole('button')[0]);
    expect(screen.getByTestId('where')).toHaveTextContent('/chat');
    await waitFor(() => expect(api.askAgent).toHaveBeenCalledTimes(1));
    expect(api.askAgent.mock.calls[0][0]).toMatchObject({
      query: 'Warangal में टमाटर अभी बेचें या रुकें?',
      home: { state: 'Telangana', district: 'Warangal' },
    });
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
    api.priceTrend.mockResolvedValue({ direction: 'downward', confidence: 0.51, samples: 45 });
    api.priceForecast.mockResolvedValue({
      horizon_days: 7,
      expected_change_pct: -2.8,
      points: [{ horizon: 7, value: 1176, lower: 1100, upper: 1250 }],
      notes: [],
    });
    api.weatherOutlook.mockRejectedValue(new Error('offline'));
  });

  it('shares the summary and offers three questions about it', async () => {
    const clipboard = vi.fn().mockResolvedValue();
    device({ clipboard });
    renderAt('/prices?crop=Tomato&state=Bihar&district=Patna', <PricePage />);
    await screen.findByTestId('price-summary');

    fireEvent.click(await screen.findByTestId('share'));
    await waitFor(() => expect(clipboard).toHaveBeenCalled());
    const text = clipboard.mock.calls[0][0];
    expect(text).toContain('Tomato · टमाटर — Patna, Bihar');
    expect(text).toContain('₹1,210/qtl');
    expect(text).toContain('Trend: Falling');
    expect(text).toContain('In 7 days, about ₹1,176/qtl');

    const chips = within(screen.getByTestId('ask-chips')).getAllByRole('button');
    expect(chips).toHaveLength(3);
    expect(chips[0]).toHaveTextContent('Patna, Bihar में टमाटर अभी बेचें या रुकें?');
  });
});

describe('price alerts', () => {
  it('open with the crop carried from the price board', async () => {
    api.tokenStore.get.mockReturnValue('token');
    api.me.mockResolvedValue({
      user: { id: 'farmer-1', name: 'Test', location: { state: 'Bihar', district: 'Patna' } },
    });
    api.listAlerts.mockResolvedValue({ alerts: [] });
    renderAt('/alerts?crop=Onion', <AlertsPage />);
    expect(await screen.findByRole('combobox', { name: /Crop/ })).toHaveValue('Onion');
  });
});
