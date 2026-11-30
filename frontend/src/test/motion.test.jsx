import { act, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import ChatDemo from '../components/ChatDemo.jsx';
import CountUp from '../components/motion/CountUp.jsx';
import PriceTicker from '../components/PriceTicker.jsx';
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
  mandiPrices: vi.fn(),
}));

const originalMatchMedia = window.matchMedia;

function prefersReducedMotion(reduce) {
  window.matchMedia = (query) => ({
    matches: reduce && query.includes('prefers-reduced-motion'),
    media: query,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
  });
}

afterEach(() => {
  window.matchMedia = originalMatchMedia;
});

describe('ChatDemo', () => {
  it('rests on a complete first exchange, so nothing is hidden if it never plays', () => {
    prefersReducedMotion(true);
    render(<ChatDemo />);
    expect(screen.getByText('इस साल गेहूं का MSP कितना है?')).toBeInTheDocument();
    expect(screen.getByText(/2585 रुपये प्रति क्विंटल/)).toBeInTheDocument();
    expect(screen.getByText('सरकारी · Official')).toBeInTheDocument();
  });

  it('describes the example once for screen readers', () => {
    render(<ChatDemo />);
    expect(screen.getByText(/Example: a farmer asks in Hindi/)).toHaveClass('sr-only');
  });
});

describe('CountUp', () => {
  it('shows the real figure from the start', () => {
    render(<CountUp value={555} />);
    // Once for sight, once for screen readers; never 0 while waiting to animate.
    expect(screen.getAllByText('555')).toHaveLength(2);
  });
});

describe('PriceTicker', () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    resetCatalogCache();
    api.mandiPrices.mockReset();
  });

  const renderTicker = () =>
    render(
      <AuthProvider>
        <PriceTicker />
      </AuthProvider>,
    );

  it('shows real rates, and says when they are reference data', async () => {
    api.mandiPrices.mockImplementation(({ crop }) =>
      Promise.resolve({
        records:
          crop === 'Onion'
            ? [
                { modal_price: 1400, market: 'Biharsharif', source: 'sample' },
                { modal_price: 1470, market: 'Sahebganj', source: 'sample' },
              ]
            : [],
      }),
    );
    renderTicker();
    expect(await screen.findAllByText('₹1,470', {}, { timeout: 4000 })).not.toHaveLength(0);
    expect(screen.getAllByText('Sahebganj')).not.toHaveLength(0);
    expect(screen.getByText('Reference data')).toBeInTheDocument();
  });

  it('shows nothing rather than a made-up rate when prices cannot be fetched', async () => {
    api.mandiPrices.mockRejectedValue(new Error('offline'));
    const { container } = renderTicker();
    await act(() => new Promise((resolve) => setTimeout(resolve, 1600)));
    expect(container).toBeEmptyDOMElement();
  });

  it('holds still for a reader who asked for less motion', async () => {
    prefersReducedMotion(true);
    api.mandiPrices.mockResolvedValue({
      records: [{ modal_price: 1470, market: 'Sahebganj', source: 'agmarknet' }],
    });
    renderTicker();
    const rates = await screen.findAllByText('₹1,470', {}, { timeout: 4000 });
    expect(rates[0].closest('ul')).not.toHaveClass('animate-marquee');
    expect(screen.queryByText('Reference data')).not.toBeInTheDocument();
  });
});
