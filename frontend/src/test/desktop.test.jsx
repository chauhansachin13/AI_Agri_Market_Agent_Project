import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import MandiTable from '../components/MandiTable.jsx';
import Sidebar from '../components/Sidebar.jsx';
import TopBar from '../components/TopBar.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { setTheme } from '../hooks/useTheme.js';
import * as api from '../services/api.js';

const { ask, chat } = vi.hoisted(() => ({ ask: vi.fn(), chat: { messages: [] } }));

vi.mock('../services/api.js', () => ({
  tokenStore: { get: vi.fn(() => null), set: vi.fn() },
  me: vi.fn(),
  supportedLanguages: vi.fn(() => Promise.resolve({ languages: [] })),
}));

// The top bar only hands the question on; the chat itself is tested elsewhere.
vi.mock('../context/QueryContext.jsx', () => ({
  useQuery: () => ({ ask, messages: chat.messages }),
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

const RECORDS = [
  record('Danapur', 1209),
  record('Patna City', 1210),
  record('Kahalgaon', 1158, { district: 'Bhagalpur' }),
];

// Shows where the app went, so a test can check a click opened the right page.
function Where() {
  const location = useLocation();
  return <p data-testid="where">{`${location.pathname}${location.search}`}</p>;
}

function renderShell(path, element) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        {element}
        <Routes>
          <Route path="*" element={<Where />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  chat.messages = [];
  api.tokenStore.get.mockReturnValue(null);
});

describe('the price table on a wide screen', () => {
  const rows = () => screen.getAllByTestId('mandi-table-row');
  const markets = () => rows().map((row) => within(row).getByRole('link').textContent);
  const ranks = () => rows().map((row) => row.querySelector('td').textContent);
  const renderTable = () =>
    render(
      <MemoryRouter>
        <MandiTable records={RECORDS} />
      </MemoryRouter>,
    );

  it('lists the highest price first and marks it the best', () => {
    renderTable();
    expect(markets()).toEqual(['Patna City', 'Danapur', 'Kahalgaon']);
    expect(ranks()).toEqual(['1', '2', '3']);
    expect(within(rows()[0]).getByText(/Best/)).toBeInTheDocument();
    expect(within(rows()[1]).queryByText(/Best/)).not.toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: /Price ₹\/qtl/ })).toHaveAttribute(
      'aria-sort',
      'descending',
    );
  });

  it('sorts by any heading, while the rank stays the price rank', () => {
    renderTable();
    const heading = () => screen.getByRole('columnheader', { name: /Mandi/ });
    const best = rows()[0];

    fireEvent.click(within(heading()).getByRole('button'));
    expect(markets()).toEqual(['Danapur', 'Kahalgaon', 'Patna City']);
    expect(ranks()).toEqual(['2', '3', '1']);
    expect(heading()).toHaveAttribute('aria-sort', 'ascending');
    // The row moved; it was not rebuilt, so its entrance does not replay.
    expect(rows()[2]).toBe(best);

    // The same heading again turns the order round.
    fireEvent.click(within(heading()).getByRole('button'));
    expect(markets()).toEqual(['Patna City', 'Kahalgaon', 'Danapur']);
    expect(heading()).toHaveAttribute('aria-sort', 'descending');

    // A price heading starts with the highest first.
    fireEvent.click(
      within(screen.getByRole('columnheader', { name: /Min/ })).getByRole('button'),
    );
    expect(markets()).toEqual(['Patna City', 'Danapur', 'Kahalgaon']);
  });

  it('finds a mandi by its name or district, keeping its price rank', () => {
    renderTable();
    const box = screen.getByLabelText(/Find a mandi/);

    fireEvent.change(box, { target: { value: 'kahal' } });
    expect(markets()).toEqual(['Kahalgaon']);
    expect(ranks()).toEqual(['3']);
    expect(screen.getByText(/1 of 3 mandis/)).toBeInTheDocument();

    fireEvent.change(box, { target: { value: 'patna' } });
    expect(markets()).toEqual(['Patna City', 'Danapur']);

    fireEvent.change(box, { target: { value: 'xyz' } });
    expect(screen.queryAllByTestId('mandi-table-row')).toHaveLength(0);
    expect(screen.getByText(/No mandi called “xyz” here/)).toBeInTheDocument();

    fireEvent.change(box, { target: { value: '' } });
    expect(markets()).toEqual(['Patna City', 'Danapur', 'Kahalgaon']);
  });

  it("opens that mandi's trend from the row or from its name", () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route path="/dashboard" element={<MandiTable records={RECORDS} />} />
          <Route path="/prices" element={<Where />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(within(rows()[0]).getByRole('link')).toHaveAttribute(
      'href',
      '/prices?crop=Tomato&state=Bihar&district=Patna',
    );

    fireEvent.click(rows()[2]);
    expect(screen.getByTestId('where')).toHaveTextContent(
      '/prices?crop=Tomato&state=Bihar&district=Bhagalpur',
    );
  });
});

describe('the top bar on a wide screen', () => {
  // jsdom lays nothing out, so every element looks hidden to the shortcut.
  // Here the bar is on screen, as it is on a desktop.
  const original = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'offsetParent');
  beforeEach(() => {
    Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
      configurable: true,
      get() {
        return this.parentNode;
      },
    });
  });
  afterEach(() => {
    if (original) Object.defineProperty(HTMLElement.prototype, 'offsetParent', original);
    else delete HTMLElement.prototype.offsetParent;
  });

  it('names the page that is open', async () => {
    renderShell('/dashboard', <TopBar />);
    expect(await screen.findByText('Mandi prices')).toBeInTheDocument();
    expect(screen.getByText('मंडी भाव')).toBeInTheDocument();
  });

  it('puts the cursor in the ask box when "/" is pressed', async () => {
    renderShell('/dashboard', <TopBar />);
    const box = await screen.findByLabelText(/Ask anything/);
    expect(fireEvent.keyDown(document.body, { key: '/' })).toBe(false);
    expect(box).toHaveFocus();

    fireEvent.keyDown(box, { key: 'Escape' });
    expect(box).not.toHaveFocus();
  });

  it('leaves "/" alone while something else is being typed', async () => {
    renderShell(
      '/alerts',
      <>
        <TopBar />
        <input aria-label="Target price" />
      </>,
    );
    const other = await screen.findByLabelText('Target price');
    other.focus();
    expect(fireEvent.keyDown(other, { key: '/' })).toBe(true);
    expect(other).toHaveFocus();
  });

  it('asks the question and opens the chat', async () => {
    renderShell('/market', <TopBar />);
    fireEvent.change(await screen.findByLabelText(/Ask anything/), {
      target: { value: 'tomato price in Patna' },
    });
    fireEvent.submit(screen.getByRole('search'));

    expect(ask).toHaveBeenCalledWith('tomato price in Patna', { languageOverride: undefined });
    expect(screen.getByTestId('where')).toHaveTextContent('/chat');
    // On the chat page its own box is the place to type, so the bar gives way.
    expect(screen.queryByRole('search')).not.toBeInTheDocument();
  });

  it('offers earlier questions first, then questions worth trying', async () => {
    chat.messages = [
      { role: 'farmer', text: 'onion price in Nashik' },
      { role: 'agent', response: {} },
      { role: 'farmer', text: 'wheat MSP' },
      { role: 'farmer', text: 'onion price in Nashik' },
    ];
    renderShell('/dashboard', <TopBar />);
    const box = await screen.findByLabelText(/Ask anything/);
    expect(box).toHaveAttribute('list', 'ask-ideas');

    const offered = [...document.querySelectorAll('#ask-ideas option')].map((option) => option.value);
    expect(offered.slice(0, 2)).toEqual(['onion price in Nashik', 'wheat MSP']);
    expect(offered.length).toBeGreaterThan(2);
    expect(new Set(offered).size).toBe(offered.length);
  });

  it('answers in the language chosen beside the box', async () => {
    renderShell('/dashboard', <TopBar />);
    fireEvent.change(await screen.findByLabelText('Answer language'), { target: { value: 'mr' } });
    fireEvent.change(screen.getByLabelText(/Ask anything/), {
      target: { value: 'कांद्याचा भाव' },
    });
    fireEvent.submit(screen.getByRole('search'));
    expect(ask).toHaveBeenCalledWith('कांद्याचा भाव', { languageOverride: 'mr' });
  });

  it('sends nothing for an empty question', async () => {
    renderShell('/market', <TopBar />);
    await screen.findByLabelText(/Ask anything/);
    fireEvent.submit(screen.getByRole('search'));
    expect(ask).not.toHaveBeenCalled();
    expect(screen.getByTestId('where')).toHaveTextContent('/market');
  });

  it("sends \"/\" to the chat's own box on the chat page", async () => {
    renderShell(
      '/chat',
      <>
        <TopBar />
        <input id="chat-input" aria-label="Your question" />
      </>,
    );
    const box = await screen.findByLabelText('Your question');
    fireEvent.keyDown(document.body, { key: '/' });
    expect(box).toHaveFocus();
  });
});

describe('the sidebar on a wide screen', () => {
  afterEach(() => setTheme('light'));

  it('lists every page with its Hindi name and marks the one that is open', async () => {
    renderShell('/dashboard', <Sidebar />);
    const nav = await screen.findByRole('navigation', { name: /Pages/ });
    expect(within(nav).getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
      '/',
      '/chat',
      '/dashboard',
      '/prices',
      '/market',
      '/alerts',
      '/accuracy',
    ]);
    const open = within(nav).getByRole('link', { name: /Mandi prices/ });
    expect(open).toHaveAttribute('aria-current', 'page');
    expect(open).toHaveTextContent('मंडी भाव');
    // On the rail only "Prices" fits under the icon; the full name is a hover hint.
    expect(open).toHaveTextContent('Prices');
    expect(open).toHaveAttribute('title', 'Mandi prices · मंडी भाव');
    expect(within(nav).getByRole('link', { name: /^Home/ })).not.toHaveAttribute('aria-current');
    expect(screen.queryByLabelText('Answer language')).not.toBeInTheDocument();
  });

  it('switches between light and dark', async () => {
    renderShell('/', <Sidebar />);
    fireEvent.click(await screen.findByRole('button', { name: /Dark mode/ }));
    expect(document.documentElement).toHaveClass('dark');
    fireEvent.click(screen.getByRole('button', { name: /Light mode/ }));
    expect(document.documentElement).not.toHaveClass('dark');
  });

  it('offers sign-in to a visitor', async () => {
    renderShell('/', <Sidebar />);
    expect(await screen.findByRole('link', { name: /Sign in/ })).toHaveAttribute('href', '/login');
  });

  it('shows who is signed in and signs them out', async () => {
    api.tokenStore.get.mockReturnValue('token');
    api.me.mockResolvedValue({
      user: { id: 'farmer-1', name: 'Test Farmer', location: { state: 'Bihar', district: 'Patna' } },
    });
    renderShell('/alerts', <Sidebar />);

    expect(await screen.findByText('Test Farmer')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Sign out/ }));

    expect(await screen.findByRole('link', { name: /Sign in/ })).toBeInTheDocument();
    expect(api.tokenStore.set).toHaveBeenCalledWith(null);
    expect(screen.getByTestId('where')).toHaveTextContent(/^\/$/);
  });
});
