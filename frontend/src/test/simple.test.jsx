import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import AskBox from '../components/AskBox.jsx';
import BottomNav from '../components/BottomNav.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { QueryProvider } from '../context/QueryContext.jsx';
import * as api from '../services/api.js';

vi.mock('../services/api.js', () => ({
  tokenStore: { get: () => null, set: () => {} },
  me: vi.fn(),
  askAgent: vi.fn(() => new Promise(() => {})),
}));

function renderHome() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <AuthProvider>
        <QueryProvider>
          <Routes>
            <Route path="/" element={<AskBox />} />
            <Route path="/chat" element={<p>chat page</p>} />
          </Routes>
        </QueryProvider>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe('asking from the home page', () => {
  beforeEach(() => {
    localStorage.clear();
    api.askAgent.mockClear();
  });

  it('sends a typed question and opens the chat', async () => {
    renderHome();
    fireEvent.change(screen.getByLabelText(/Ask about your crop/), {
      target: { value: 'onion price in Nashik' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'पूछें · Ask' }));
    expect(await screen.findByText('chat page')).toBeInTheDocument();
    await waitFor(() => expect(api.askAgent).toHaveBeenCalledTimes(1));
    expect(api.askAgent.mock.calls[0][0].query).toBe('onion price in Nashik');
  });

  it('asks a suggested question in one tap', async () => {
    renderHome();
    fireEvent.click(screen.getByRole('button', { name: 'इस साल गेहूं का MSP कितना है?' }));
    expect(await screen.findByText('chat page')).toBeInTheDocument();
    expect(api.askAgent.mock.calls[0][0].query).toBe('इस साल गेहूं का MSP कितना है?');
  });

  it('will not send an empty question', () => {
    renderHome();
    expect(screen.getByRole('button', { name: 'पूछें · Ask' })).toBeDisabled();
  });
});

describe('BottomNav', () => {
  it('offers the five main places, and marks the one you are on', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <BottomNav />
      </MemoryRouter>,
    );
    const tabs = screen.getAllByRole('link');
    expect(tabs.map((tab) => tab.getAttribute('aria-label'))).toEqual([
      'Home · होम', 'Ask · पूछें', 'Prices · भाव', 'Market · बाज़ार', 'Alerts · अलर्ट',
    ]);
    expect(screen.getByRole('link', { name: 'Prices · भाव' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: 'Home · होम' })).not.toHaveAttribute('aria-current');
  });
});
