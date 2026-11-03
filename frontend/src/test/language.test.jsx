import { act, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AuthProvider, useAuth } from '../context/AuthContext.jsx';

const profile = { current: { name: 'Test', preferredLanguage: 'hi' } };

vi.mock('../services/api.js', () => ({
  tokenStore: { get: () => 'token', set: () => {} },
  me: () => Promise.resolve({ user: profile.current }),
  updateProfile: (updates) => Promise.resolve({ user: { ...profile.current, ...updates } }),
}));

function Probe() {
  const { language, setLanguage, loading, updateProfile } = useAuth();
  if (loading) return null;
  return (
    <div>
      <span data-testid="language">{language}</span>
      <button type="button" onClick={() => setLanguage('auto')}>auto</button>
      <button type="button" onClick={() => updateProfile({ preferredLanguage: 'ta' })}>
        save tamil
      </button>
    </div>
  );
}

const shown = () => screen.getByTestId('language').textContent;

describe('answer language', () => {
  beforeEach(() => {
    localStorage.clear();
    profile.current = { name: 'Test', preferredLanguage: 'hi' };
  });

  it('follows the profile until the farmer picks', async () => {
    render(<AuthProvider><Probe /></AuthProvider>);
    await waitFor(() => expect(shown()).toBe('hi'));
  });

  it('lets "Auto" override a profile preference', async () => {
    // The internal state already said 'auto', so React skipped the update and
    // the menu snapped back to the profile's Hindi: a Tamil question was then
    // answered in Hindi.
    render(<AuthProvider><Probe /></AuthProvider>);
    await waitFor(() => expect(shown()).toBe('hi'));
    act(() => screen.getByText('auto').click());
    expect(shown()).toBe('auto');
  });

  it('applies a language saved on the profile straight away', async () => {
    render(<AuthProvider><Probe /></AuthProvider>);
    await waitFor(() => expect(shown()).toBe('hi'));
    await act(async () => screen.getByText('save tamil').click());
    expect(shown()).toBe('ta');
  });

  it('a new account answers in the language of each question', async () => {
    profile.current = { name: 'New', preferredLanguage: 'auto' };
    render(<AuthProvider><Probe /></AuthProvider>);
    await waitFor(() => expect(shown()).toBe('auto'));
  });
});
