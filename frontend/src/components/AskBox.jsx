import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { useQuery } from '../context/QueryContext.jsx';
import { SPEECH_TAGS, suggestionsFor } from '../data/questions.js';
import { useVoice } from '../hooks/useVoice.js';

/**
 * The one thing the home page is for: asking. Type or speak, press the
 * button, and the answer opens in the chat. No page to find first.
 */
export default function AskBox() {
  const { ask } = useQuery();
  const { language } = useAuth();
  const navigate = useNavigate();
  const voice = useVoice({ lang: SPEECH_TAGS[language] || 'hi-IN' });
  const [draft, setDraft] = useState('');

  // What was heard goes into the box, so a misheard word can be fixed.
  useEffect(() => {
    if (voice.transcript) setDraft(voice.transcript);
  }, [voice.transcript]);

  const go = (text) => {
    const question = String(text || '').trim();
    if (!question) return;
    voice.reset();
    // The question is sent now and the chat shows it arriving.
    ask(question, { languageOverride: language === 'auto' ? undefined : language });
    navigate('/chat');
  };

  const quick = suggestionsFor(language === 'auto' ? 'hi' : language).slice(0, 3);

  return (
    <div className="mt-8 max-w-xl">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          go(draft);
        }}
        className="flex items-center gap-2 rounded-2xl border-2 border-mandi-500/40 bg-[rgb(var(--surface))] p-2 shadow-lift transition-colors focus-within:border-mandi-500"
      >
        <label htmlFor="home-ask" className="sr-only">
          Ask about your crop · अपनी फसल के बारे में पूछिए
        </label>
        <span aria-hidden="true" className="pl-2 text-xl">
          🌾
        </span>
        <input
          id="home-ask"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={language === 'en' ? 'Type or speak your question' : 'सवाल लिखें या बोलें…'}
          autoComplete="off"
          enterKeyHint="send"
          className="min-w-0 flex-1 bg-transparent px-1 py-3 text-base outline-none placeholder:text-soil-400"
        />
        {voice.supported && (
          <button
            type="button"
            onClick={voice.listening ? voice.stop : voice.start}
            aria-pressed={voice.listening}
            aria-label={voice.listening ? 'Stop listening' : 'Speak your question · बोलकर पूछें'}
            className={`relative flex h-12 w-12 shrink-0 items-center justify-center rounded-xl text-xl transition ${
              voice.listening ? 'bg-red-600 text-white' : 'bg-mandi-50 hover:bg-mandi-100 dark:bg-mandi-500/15'
            }`}
          >
            {voice.listening &&
              [0, 1].map((ring) => (
                <span
                  key={ring}
                  aria-hidden="true"
                  className="absolute inset-0 animate-pulse-ring rounded-xl bg-red-500/50"
                  style={{ animationDelay: `${ring * 0.8}s` }}
                />
              ))}
            <span aria-hidden="true" className="relative">
              {voice.listening ? '⏹' : '🎤'}
            </span>
          </button>
        )}
        <button
          type="submit"
          disabled={!draft.trim()}
          className="btn-primary shine-on-hover h-12 shrink-0 px-4 text-base sm:px-5"
        >
          पूछें
          {/* On a phone the button stays short; its name is the same everywhere. */}
          <span className="sr-only sm:not-sr-only"> · Ask</span>
        </button>
      </form>

      {voice.error && (
        <p className="mt-2 text-xs text-red-700 dark:text-red-300">
          Could not hear you ({voice.error}). Please type instead · बोल नहीं पाए, लिखकर पूछें।
        </p>
      )}

      <ul className="mt-3 flex flex-wrap gap-2" aria-label="Questions to try · ये पूछकर देखें">
        {quick.map((question) => (
          <li key={question}>
            <button
              type="button"
              onClick={() => go(question)}
              className="rounded-full border border-mandi-600/25 bg-[rgb(var(--surface))]/80 px-3 py-1.5 text-sm transition hover:-translate-y-0.5 hover:border-mandi-500/50 hover:bg-mandi-50 dark:hover:bg-white/5"
            >
              {question}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
