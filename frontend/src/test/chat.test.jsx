import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import ChatBot, { excerpt } from '../components/ChatBot.jsx';
import { AuthProvider } from '../context/AuthContext.jsx';
import { nextTopic, QueryProvider } from '../context/QueryContext.jsx';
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
  askAgent: vi.fn(),
}));

const PRICE_ANSWER = {
  intent: 'price_query',
  crop: 'Onion',
  state: 'Maharashtra',
  district: 'Nashik',
  answer_mode: 'market',
  answer_language: 'en',
  answer: 'Onion is selling at about Rs 1475 per quintal at Lasalgaon mandi.',
  english_answer: 'Onion is selling at about Rs 1475 per quintal at Lasalgaon mandi.',
  hindi_answer: 'लासलगांव मंडी में प्याज का भाव लगभग 1475 रुपये प्रति क्विंटल है।',
  confidence_score: 0.82,
  live_mandi_prices: [],
  follow_ups: [{ kind: 'sell', label: 'Sell or wait?', query: 'Should I sell now or wait?' }],
  sources: [
    {
      id: 'price',
      kind: 'price',
      title: 'Mandi prices',
      text: 'Lasalgaon, Nashik · 2026-11-28',
      source: 'Agmarknet, Government of India',
      url: 'https://agmarknet.gov.in',
      authority: 'official',
    },
  ],
};

const CLARIFY_ANSWER = {
  intent: 'price_query',
  crop: null,
  answer_mode: 'clarify',
  answer_language: 'hi',
  answer: 'आप किस फसल के बारे में जानना चाहते हैं? फसल का नाम बताइए या नीचे से चुनिए।',
  confidence_score: 0,
  clarification: { need: 'crop', options: [{ commodity: 'Onion', label: 'प्याज' }] },
  follow_ups: [],
  sources: [],
};

function renderChat() {
  return render(
    <AuthProvider>
      <QueryProvider>
        <ChatBot />
      </QueryProvider>
    </AuthProvider>,
  );
}

async function askFirst(response) {
  api.askAgent.mockResolvedValueOnce(response);
  fireEvent.change(await screen.findByLabelText('Ask a question about mandi prices'), {
    target: { value: 'onion price in Nashik' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'भेजें' }));
  await screen.findByText(response.answer);
}

const lastCall = () => api.askAgent.mock.calls.at(-1)[0];

describe('chat', () => {
  beforeEach(() => {
    localStorage.clear();
    resetCatalogCache();
    api.askAgent.mockReset();
    // jsdom performs no layout, so it has no scrolling either.
    Element.prototype.scrollIntoView = vi.fn();
  });

  afterEach(() => {
    delete window.speechSynthesis;
    delete globalThis.SpeechSynthesisUtterance;
  });

  it('asks a suggested question in one tap', async () => {
    api.askAgent.mockResolvedValueOnce(PRICE_ANSWER);
    renderChat();
    fireEvent.click(await screen.findByText('क्या मुझे अभी प्याज बेच देना चाहिए?'));
    await waitFor(() => expect(api.askAgent).toHaveBeenCalledTimes(1));
    expect(lastCall().query).toBe('क्या मुझे अभी प्याज बेच देना चाहिए?');
    expect(lastCall().context).toBeUndefined(); // nothing to carry yet
  });

  it('sends a follow-up with the crop and place of the answer before it', async () => {
    renderChat();
    await askFirst(PRICE_ANSWER);

    api.askAgent.mockResolvedValueOnce({ ...PRICE_ANSWER, answer: 'Wait a week.' });
    fireEvent.click(screen.getByRole('button', { name: 'Sell or wait?' }));
    await waitFor(() => expect(api.askAgent).toHaveBeenCalledTimes(2));
    expect(lastCall().query).toBe('Should I sell now or wait?');
    expect(lastCall().context).toEqual({
      crop: 'Onion', state: 'Maharashtra', district: 'Nashik', intent: 'price_query',
    });
  });

  it('offers crops to pick when the question named none', async () => {
    renderChat();
    await askFirst(CLARIFY_ANSWER);
    expect(screen.getByRole('group', { name: 'फसल चुनें' })).toBeInTheDocument();

    api.askAgent.mockResolvedValueOnce(PRICE_ANSWER);
    fireEvent.click(screen.getByRole('button', { name: 'प्याज' }));
    await waitFor(() => expect(api.askAgent).toHaveBeenCalledTimes(2));
    expect(lastCall().query).toBe('प्याज');
  });

  it('shows where an answer came from, and which sources are official', async () => {
    renderChat();
    await askFirst(PRICE_ANSWER);
    expect(screen.getByText('Sources (1)')).toBeInTheDocument();
    expect(screen.getByText('Official')).toBeInTheDocument();
    const link = screen.getByRole('link', { name: 'Agmarknet, Government of India' });
    expect(link).toHaveAttribute('href', 'https://agmarknet.gov.in');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('shows the topic being carried, and drops it on request', async () => {
    renderChat();
    await askFirst(PRICE_ANSWER);
    expect(screen.getByTestId('topic')).toHaveTextContent('Onion · Nashik');

    fireEvent.click(screen.getByRole('button', { name: 'Start a new topic' }));
    expect(screen.queryByTestId('topic')).not.toBeInTheDocument();

    api.askAgent.mockResolvedValueOnce({ ...PRICE_ANSWER, answer: 'Tomato answer.' });
    fireEvent.change(screen.getByLabelText('Ask a question about mandi prices'), {
      target: { value: 'tomato price in Pune' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'भेजें' }));
    await waitFor(() => expect(api.askAgent).toHaveBeenCalledTimes(2));
    expect(lastCall().context).toBeUndefined();
  });

  it('reads an answer aloud in the language it was written in', async () => {
    const speak = vi.fn();
    window.speechSynthesis = { speak, cancel: vi.fn() };
    globalThis.SpeechSynthesisUtterance = class {
      constructor(text) {
        this.text = text;
      }
    };
    renderChat();
    await askFirst({
      ...PRICE_ANSWER,
      answer_language: 'ta',
      answer: 'வெங்காயம் விலை ஒரு குவிண்டாலுக்கு சுமார் 1475 ரூபாய்.',
    });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Listen to this answer' }));
    });
    // On "Auto" the answer chose Tamil; reading it with a Hindi voice was the bug.
    expect(speak).toHaveBeenCalledTimes(1);
    expect(speak.mock.calls[0][0].lang).toBe('ta-IN');
  });
});

describe('nextTopic', () => {
  it('keeps what the new answer leaves empty', () => {
    const before = { crop: 'Onion', state: 'Maharashtra', district: 'Nashik', intent: 'price_query' };
    expect(nextTopic(before, { crop: 'Tomato', intent: 'sell_advice' })).toEqual({
      crop: 'Tomato', state: 'Maharashtra', district: 'Nashik', intent: 'sell_advice',
    });
  });

  it('does not take the question of an answer that did not understand it', () => {
    const before = { crop: 'Onion', intent: 'price_query' };
    expect(nextTopic(before, { intent: 'price_query', answer_mode: 'help' })).toEqual(before);
    expect(nextTopic(before, null)).toBe(before);
  });
});

describe('excerpt', () => {
  it('cuts a long passage at a word, and leaves a short one alone', () => {
    expect(excerpt('short text')).toBe('short text');
    const long = 'word '.repeat(80).trim();
    const cut = excerpt(long);
    expect(cut.length).toBeLessThanOrEqual(221);
    expect(cut.endsWith('word…')).toBe(true);
  });
});

describe('answer parts', () => {
  beforeEach(() => {
    localStorage.clear();
    resetCatalogCache();
    api.askAgent.mockReset();
    Element.prototype.scrollIntoView = vi.fn();
  });

  it('lays an answer out by part, with its figures picked out', async () => {
    renderChat();
    api.askAgent.mockResolvedValueOnce({
      ...PRICE_ANSWER,
      answer: 'Onion is about Rs 1475 at Lasalgaon. Wait a week. Note: offline data.',
      answer_parts: [
        { kind: 'price', text: 'Onion is about Rs 1475 at Lasalgaon on 2026-11-30.' },
        { kind: 'advice', text: 'Wait a week.' },
        { kind: 'note', text: 'Note: offline data.' },
      ],
    });
    fireEvent.change(await screen.findByLabelText('Ask a question about mandi prices'), {
      target: { value: 'onion price' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'भेजें' }));
    expect(await screen.findByText('1475')).toContainHTML('strong');
    expect(screen.getByText('Wait a week.')).toBeInTheDocument();
    expect(screen.getByText('Note: offline data.')).toBeInTheDocument();
    // A date is not a figure to pick out.
    expect(screen.queryByText('2026')).not.toBeInTheDocument();
  });
});
