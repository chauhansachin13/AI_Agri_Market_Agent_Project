import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { useQuery } from '../context/QueryContext.jsx';
import { SPEECH_TAGS, suggestionsFor } from '../data/questions.js';
import { useVoice } from '../hooks/useVoice.js';
import { stagger } from '../motion/stagger.js';
import Icon from './Icon.jsx';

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
    <div className="mt-3">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          go(draft);
        }}
        className="flex items-center gap-1.5 rounded-2xl border bg-soil-50 p-1.5 transition-colors focus-within:border-navy-500 focus-within:bg-[rgb(var(--surface))] dark:bg-white/[0.04]"
      >
        <label htmlFor="home-ask" className="sr-only">
          Ask about your crop · अपनी फसल के बारे में पूछिए
        </label>
        <Icon name="search" className="ml-2 h-5 w-5 shrink-0 text-soil-400" />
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
            title={voice.listening ? 'Stop listening · रोकें' : 'Speak your question · बोलकर पूछें'}
            className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition-colors ${
              voice.listening
                ? 'bg-red-600 text-white'
                : 'text-navy-700 hover:bg-soil-200/70 dark:text-navy-200 dark:hover:bg-white/10'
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
            <Icon name={voice.listening ? 'stop' : 'mic'} className="relative h-5 w-5" />
          </button>
        )}
        <button
          type="submit"
          disabled={!draft.trim()}
          className="btn-primary h-11 shrink-0 px-4 sm:px-5"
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
        {quick.map((question, index) => (
          <li key={question} className="animate-pop-in" style={stagger(index + 2, 60)}>
            <button
              type="button"
              onClick={() => go(question)}
              className="ripple rounded-full border px-3 py-1.5 text-left text-sm text-navy-800 transition-colors hover:border-navy-300 hover:bg-navy-50 active:bg-navy-100 dark:text-navy-100 dark:hover:bg-white/5"
            >
              {question}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
