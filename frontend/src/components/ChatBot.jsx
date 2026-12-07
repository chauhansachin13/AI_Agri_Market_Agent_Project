import { useEffect, useRef, useState } from 'react';

import { useAuth } from '../context/AuthContext.jsx';
import { useQuery } from '../context/QueryContext.jsx';
import useCatalog from '../hooks/useCatalog.js';
import { useLocation } from '../hooks/useLocation.js';
import { useVoice } from '../hooks/useVoice.js';
import { SPEECH_TAGS, suggestionsFor } from '../data/questions.js';
import { stagger } from '../motion/stagger.js';
import ConfidenceBar from './ConfidenceBar.jsx';
import Icon from './Icon.jsx';
import ShareButton from './ShareButton.jsx';

// The few words the chat itself says, in the language of the answer beside
// them. Bhojpuri and Maithili fall back to Hindi, as the answers' own
// templates do.
const WORDS = {
  sources: { en: 'Sources', hi: 'स्रोत', mr: 'स्रोत', bn: 'সূত্র', ta: 'ஆதாரங்கள்' },
  official: { en: 'Official', hi: 'सरकारी', mr: 'सरकारी', bn: 'সরকারি', ta: 'அரசு' },
  reference: { en: 'Reference', hi: 'संदर्भ', mr: 'संदर्भ', bn: 'তথ্যসূত্র', ta: 'குறிப்பு' },
  estimate: { en: 'Estimate', hi: 'अनुमान', mr: 'अंदाज', bn: 'আনুমানিক', ta: 'மதிப்பீடு' },
  next: { en: 'Ask next', hi: 'आगे पूछें', mr: 'पुढे विचारा', bn: 'পরের প্রশ্ন', ta: 'அடுத்து கேளுங்கள்' },
  crops: { en: 'Pick a crop', hi: 'फसल चुनें', mr: 'पीक निवडा', bn: 'ফসল বাছুন', ta: 'பயிரைத் தேர்ந்தெடுக்கவும்' },
  locate: {
    en: 'Use my location', hi: 'मेरी लोकेशन लें', mr: 'माझे ठिकाण वापरा',
    bn: 'আমার অবস্থান নিন', ta: 'என் இருப்பிடத்தைப் பயன்படுத்து',
  },
  listen: { en: 'Listen', hi: 'सुनें', mr: 'ऐका', bn: 'শুনুন', ta: 'கேளுங்கள்' },
  share: { en: 'Share', hi: 'साझा करें', mr: 'शेअर करा', bn: 'শেয়ার করুন', ta: 'பகிர்' },
  about: { en: 'Talking about', hi: 'बात हो रही है', mr: 'विषय', bn: 'বিষয়', ta: 'பேசுவது' },
  forget: {
    en: 'Start a new topic', hi: 'नया विषय शुरू करें', mr: 'नवा विषय', bn: 'নতুন বিষয়',
    ta: 'புதிய தலைப்பு',
  },
};

export const word = (key, language) =>
  WORDS[key][language] || WORDS[key][language === 'bho' || language === 'mai' ? 'hi' : 'en'];

// A source's passage, cut at a word near `limit`. Not CSS line-clamp: its
// -webkit-box layout reports the whole passage on one line as its minimum
// width, which stretched the chat to 3,000 px on a phone.
export function excerpt(text, limit = 220) {
  const value = String(text || '');
  if (value.length <= limit) return value;
  const cut = value.lastIndexOf(' ', limit);
  return `${value.slice(0, cut > limit / 2 ? cut : limit).trimEnd()}…`;
}

const BADGE = {
  official: 'chip-mandi',
  reference: 'chip-neutral',
  estimate: 'chip-harvest',
};

function Sources({ sources, language }) {
  if (!sources?.length) return null;
  return (
    <details className="mt-3 rounded-xl bg-soil-50 px-3 py-2 text-xs dark:bg-white/[0.04]">
      <summary className="flex cursor-pointer select-none items-center gap-1.5 font-semibold text-navy-800 dark:text-navy-100">
        <Icon name="book" className="h-3.5 w-3.5" />
        {word('sources', language)} ({sources.length})
      </summary>
      <ul className="mt-2 space-y-2" data-testid="sources">
        {sources.map((source) => (
          <li key={source.id}>
            <p className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{source.title}</span>
              <span className={BADGE[source.authority] || 'chip-neutral'}>
                {word(source.authority in BADGE ? source.authority : 'reference', language)}
              </span>
            </p>
            {source.text && <p className="muted mt-0.5 break-words">{excerpt(source.text)}</p>}
            <p className="muted mt-0.5">
              {source.url ? (
                <a
                  href={source.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-navy-700 underline underline-offset-2 dark:text-navy-200"
                >
                  {source.source}
                </a>
              ) : (
                source.source
              )}
            </p>
          </li>
        ))}
      </ul>
    </details>
  );
}

function Chips({ label, items, onPick, disabled }) {
  if (!items.length) return null;
  return (
    <div className="mt-3" role="group" aria-label={label}>
      <p className="muted mb-1.5 text-xs font-medium">{label}</p>
      <div className="flex flex-wrap gap-2">
        {items.map((item) => (
          <button
            key={item.key}
            type="button"
            disabled={disabled}
            onClick={() => onPick(item.query)}
            className="rounded-full border px-3 py-1.5 text-sm text-navy-800 transition-colors hover:border-navy-300 hover:bg-navy-50 active:bg-navy-100 disabled:opacity-50 dark:text-navy-100 dark:hover:bg-white/5"
          >
            {item.label}
          </button>
        ))}
      </div>
    </div>
  );
}

// What each kind of sentence in an answer is, at a glance.
const PART_ICON = {
  price: 'rupee',
  others: 'store',
  advice: 'checkCircle',
  forecast: 'clock',
  season: 'calendar',
  buyers: 'users',
  knowledge: 'book',
  msp_compare: 'scale',
  weather: 'cloud',
  overview: 'prices',
  clarify: 'info',
  help: 'info',
  none: 'search',
};
const TREND_ICON = { upward: 'arrowUp', downward: 'arrowDown' };

// Dates stay plain; every other figure is what a farmer scans for.
const FIGURE = /(\d{4}-\d{2}-\d{2})|(\d[\d,]*(?:\.\d+)?)/g;

export function Figures({ text }) {
  const out = [];
  let last = 0;
  for (const match of String(text).matchAll(FIGURE)) {
    if (match.index > last) out.push(String(text).slice(last, match.index));
    out.push(
      match[2] ? (
        <strong key={match.index} className="font-bold text-navy-800 dark:text-white">
          {match[0]}
        </strong>
      ) : (
        match[0]
      ),
    );
    last = match.index + match[0].length;
  }
  out.push(String(text).slice(last));
  return out;
}

/** The answer laid out by what each sentence is. */
function AnswerParts({ parts, language, trend }) {
  const main = parts.filter((part) => part.kind !== 'note');
  const notes = parts.filter((part) => part.kind === 'note');
  return (
    <div lang={language} className="space-y-2 text-sm leading-relaxed">
      {main.map((part, index) => (
        <p
          key={index}
          // The answer arrives line by line, a beat apart.
          style={stagger(index, 70)}
          className={`flex animate-rise-in gap-2.5 ${
            part.kind === 'advice' ? 'rounded-xl bg-navy-50 px-3 py-2 dark:bg-navy-500/15' : ''
          }`}
        >
          <Icon
            name={part.kind === 'trend' ? TREND_ICON[trend] || 'flat' : PART_ICON[part.kind] || 'info'}
            className="mt-[0.2rem] h-4 w-4 shrink-0 text-navy-600 dark:text-navy-200"
          />
          <span className="min-w-0 break-words">
            <Figures text={part.text} />
          </span>
        </p>
      ))}
      {notes.map((part, index) => (
        <p key={`note-${index}`} className="muted flex gap-2.5 text-xs">
          <Icon name="info" className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span className="min-w-0 break-words">{part.text}</span>
        </p>
      ))}
    </div>
  );
}

/** The sell-or-wait call, as a plain chip. */
function Verdict({ sell }) {
  return (
    <span className={sell ? 'chip-mandi' : 'chip-harvest'}>
      <Icon name={sell ? 'check' : 'clock'} className="h-3.5 w-3.5" />
      {sell ? 'बेचें · SELL' : 'रुकें · WAIT'}
    </span>
  );
}

function AgentBubble({ response, language, onSpeak, onAsk, interactive, pending, geo }) {
  // On 'auto' the agent decided the language, so the bubble must follow the
  // response rather than the picker — otherwise a Marathi answer would be
  // labelled and read aloud as Hindi.
  const shown = language === 'auto' ? response.answer_language || 'hi' : language;

  // Prefer the answer the agent actually produced for this language; fall back
  // to the schema's Hindi/English pair when the language has no dedicated text.
  const answer =
    response.answers?.[shown] ||
    response.answer ||
    (shown === 'en' ? response.english_answer : response.hindi_answer);
  const alternate = shown === 'en' ? response.hindi_answer : response.english_answer;
  const [showAlternate, setShowAlternate] = useState(false);

  const clarification = response.clarification;
  const cropChoices = (clarification?.need === 'crop' ? clarification.options : []).map(
    (option) => ({ key: option.commodity, label: option.label, query: option.label }),
  );
  const followUps = (response.follow_ups || []).map((item) => ({
    key: item.kind, label: item.label, query: item.query,
  }));

  return (
    <div className="surface min-w-0 max-w-[92%] rounded-bl-md p-4 sm:max-w-[85%] lg:max-w-[46rem]">
      {/* The typed parts describe the answer in its own language; a
          translation shown instead is plain text. */}
      {response.answer_parts?.length > 0 && shown === response.answer_language ? (
        <AnswerParts
          parts={response.answer_parts}
          language={shown}
          trend={response.trend_analysis?.direction}
        />
      ) : (
        <p lang={shown} className="whitespace-pre-wrap break-words text-sm leading-relaxed">
          {answer}
        </p>
      )}

      {alternate && alternate !== answer && (
        <>
          <button
            type="button"
            onClick={() => setShowAlternate((value) => !value)}
            className="mt-2 text-xs font-semibold text-navy-700 underline-offset-2 hover:underline dark:text-navy-200"
          >
            {showAlternate
              ? 'Hide translation'
              : shown === 'en'
                ? 'हिंदी में देखें'
                : 'Show in English'}
          </button>
          {showAlternate && (
            <p lang={shown === 'en' ? 'hi' : 'en'} className="mt-2 border-t pt-2 text-sm opacity-80">
              {alternate}
            </p>
          )}
        </>
      )}

      {interactive && (
        <>
          <Chips label={word('crops', shown)} items={cropChoices} onPick={onAsk} disabled={pending} />
          {clarification?.need === 'place' && geo.supported && geo.status !== 'ready' && (
            <button type="button" onClick={geo.request} className="btn-subtle mt-3 text-xs">
              <Icon name="pin" className="h-4 w-4" /> {word('locate', shown)}
            </button>
          )}
          <Chips label={word('next', shown)} items={followUps} onPick={onAsk} disabled={pending} />
        </>
      )}

      <Sources sources={response.sources} language={shown} />

      <footer className="mt-3 flex flex-wrap items-center gap-3">
        {response.answer_mode !== 'help' && response.answer_mode !== 'clarify' && (
          <ConfidenceBar score={response.confidence_score} compact />
        )}
        {response.prediction && <Verdict sell={response.prediction.recommendation === 'SELL'} />}
        <button
          type="button"
          onClick={() => onSpeak(answer, SPEECH_TAGS[shown] || 'hi-IN')}
          className="ml-auto flex items-center gap-1.5 rounded-full bg-soil-100 px-3 py-1.5 text-xs font-semibold text-navy-800 hover:bg-soil-200 dark:bg-white/[0.06] dark:text-navy-100"
          aria-label="Listen to this answer"
        >
          <Icon name="speaker" className="h-4 w-4" /> {word('listen', shown)}
        </button>
        <ShareButton
          text={`${answer}\n\n— Agri Market AI`}
          title="Agri Market AI"
          label={word('share', shown)}
          hi={null}
          className="flex items-center gap-1.5 rounded-full bg-soil-100 px-3 py-1.5 text-xs font-semibold text-navy-800 hover:bg-soil-200 dark:bg-white/[0.06] dark:text-navy-100"
        />
      </footer>
    </div>
  );
}

function cropLabel(catalog, commodity, language) {
  const crop = catalog.crops.find((item) => item.commodity === commodity);
  const labels = crop?.labels || {};
  return labels[language] || labels[language === 'bho' || language === 'mai' ? 'hi' : 'en']
    || labels.en || commodity;
}

export default function ChatBot() {
  const { ask, messages, pending, reset, about, forget, latest } = useQuery();
  const { language } = useAuth();
  const catalog = useCatalog();
  const voice = useVoice({ lang: SPEECH_TAGS[language] || 'hi-IN' });
  const geo = useLocation();
  const [draft, setDraft] = useState('');
  const endRef = useRef(null);

  // The chat's own words follow the last answer when the language is 'auto'.
  const shown = language === 'auto' ? latest?.answer_language || 'hi' : language;

  // Voice transcription feeds the same input box the keyboard does, so the
  // farmer can correct a misheard word before sending.
  useEffect(() => {
    if (voice.transcript) setDraft(voice.transcript);
  }, [voice.transcript]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages.length, pending]);

  const send = async (text) => {
    const question = String(text || '').trim();
    if (!question || pending) return;
    setDraft('');
    voice.reset();
    await ask(question, {
      ...(geo.coordinates ? { coordinates: geo.coordinates } : {}),
      // 'auto' sends nothing, so detection decides.
      languageOverride: language === 'auto' ? undefined : language,
    });
  };

  const submit = (event) => {
    event?.preventDefault();
    send(draft);
  };

  const lastAgent = messages.map((m) => m.role).lastIndexOf('agent');
  const topic = [
    about.crop && cropLabel(catalog, about.crop, shown),
    about.district || about.state,
  ].filter(Boolean);

  return (
    <section className="flex h-full min-h-0 flex-col" data-testid="chatbot">
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-1" role="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="surface overflow-hidden">
            <div className="flex items-start gap-3 p-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-navy-700 text-white dark:bg-navy-300 dark:text-navy-950">
                <Icon name="sprout" />
              </span>
              <div>
                <h2 className="text-base font-semibold">नमस्ते! मैं आपका मंडी सहायक हूँ।</h2>
                <p className="muted mt-0.5 text-sm">
                  भाव, MSP, कब बेचें, कैसे रखें या मौसम — कुछ भी पूछें। नीचे से कोई सवाल चुनें।
                </p>
              </div>
            </div>
            <ul className="divide-y border-t">
              {suggestionsFor(language === 'auto' ? 'hi' : language).map((suggestion, index) => (
                <li key={suggestion} className="animate-rise-in" style={stagger(index + 1, 55)}>
                  <button
                    type="button"
                    onClick={() => send(suggestion)}
                    disabled={pending}
                    className="ripple flex w-full items-center gap-3 px-4 py-3 text-left text-sm transition-colors hover:bg-soil-50 active:bg-soil-100 dark:hover:bg-white/[0.03]"
                  >
                    <Icon name="chat" className="h-4 w-4 shrink-0 text-navy-500 dark:text-navy-300" />
                    <span className="flex-1">{suggestion}</span>
                    <Icon name="chevronRight" className="h-4 w-4 shrink-0 text-soil-400" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {messages.map((message, index) => {
          if (message.role === 'farmer') {
            return (
              <div key={index} className="flex animate-slide-in-right justify-end">
                <p className="max-w-[80%] break-words rounded-2xl rounded-br-md bg-navy-700 px-4 py-2.5 text-sm text-white dark:bg-navy-600 lg:max-w-prose">
                  {message.text}
                </p>
              </div>
            );
          }
          if (message.role === 'error') {
            return (
              <div key={index} className="flex animate-rise-in justify-start">
                <p className="max-w-[85%] rounded-2xl bg-red-100 px-4 py-2.5 text-sm text-red-900 dark:bg-red-900/30 dark:text-red-200">
                  {message.text}
                </p>
              </div>
            );
          }
          return (
            <div key={index} className="flex animate-rise-in justify-start">
              <AgentBubble
                response={message.response}
                language={language}
                onSpeak={voice.speak}
                onAsk={send}
                interactive={index === lastAgent}
                pending={pending}
                geo={geo}
              />
            </div>
          );
        })}

        {pending && (
          <div
            className="flex w-fit animate-rise-in items-center gap-2 rounded-2xl rounded-bl-md border bg-[rgb(var(--surface))] px-4 py-3 text-sm"
            data-testid="thinking"
          >
            {/* Three dots that bounce in turn, as a typing indicator does. */}
            {[0, 1, 2].map((dot) => (
              <span
                key={dot}
                aria-hidden="true"
                className="h-2 w-2 animate-typing rounded-full bg-navy-500 dark:bg-navy-300"
                style={{ animationDelay: `${dot * 0.15}s` }}
              />
            ))}
            <span className="muted ml-1">सोच रहा हूँ…</span>
          </div>
        )}
        {/* Room for the sticky box and the bottom bar when scrolled here. */}
        <div ref={endRef} className="scroll-mb-40 lg:scroll-mb-0" />
      </div>

      {topic.length > 0 && (
        <div className="mt-3 flex items-center gap-2 text-xs" data-testid="topic">
          <span className="muted">{word('about', shown)}:</span>
          <span className="chip bg-navy-50 text-navy-800 dark:bg-navy-500/15 dark:text-navy-100">
            {topic.join(' · ')}
            <button
              type="button"
              onClick={forget}
              className="-mr-1 rounded-full p-0.5 hover:bg-navy-100 dark:hover:bg-white/10"
              aria-label={word('forget', shown)}
              title={word('forget', shown)}
            >
              <Icon name="close" className="h-3 w-3" />
            </button>
          </span>
        </div>
      )}

      {/* On a phone the box to ask in stays above the bottom bar, wherever
          the conversation is scrolled to; on a wide screen it sits below it. */}
      <form
        onSubmit={submit}
        className="sticky bottom-[calc(5.25rem+env(safe-area-inset-bottom))] z-30 mt-3 flex items-end gap-2 rounded-2xl border bg-[rgb(var(--surface))] p-2 shadow-lift lg:static lg:shadow-card"
      >
        <label className="sr-only" htmlFor="chat-input">
          Ask a question about mandi prices
        </label>
        <input
          id="chat-input"
          className="field h-11 border-0 bg-soil-50 text-base dark:bg-white/[0.04]"
          enterKeyHint="send"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={language === 'en' ? 'Ask about mandi prices…' : 'मंडी भाव पूछिए…'}
          autoComplete="off"
          disabled={pending}
        />

        {voice.supported && (
          <button
            type="button"
            onClick={voice.listening ? voice.stop : voice.start}
            className={`btn relative h-11 w-11 shrink-0 p-0 ${
              voice.listening
                ? 'bg-red-600 text-white'
                : 'text-navy-700 hover:bg-soil-100 dark:text-navy-200 dark:hover:bg-white/10'
            }`}
            aria-pressed={voice.listening}
            aria-label={voice.listening ? 'Stop listening' : 'Speak your question'}
            title={voice.listening ? 'Stop listening · रोकें' : 'Speak your question · बोलकर पूछें'}
          >
            {/* While listening, rings spread out like sound from the mic. */}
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
          className="btn-primary h-11 shrink-0"
          disabled={pending || !draft.trim()}
        >
          {pending ? '…' : 'भेजें'}
          <Icon name="send" className="h-4 w-4" />
        </button>
      </form>

      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs opacity-60">
        {geo.supported && (
          <button type="button" onClick={geo.request} className="flex items-center gap-1 hover:opacity-100">
            <Icon name="pin" className="h-3.5 w-3.5" />
            {geo.status === 'ready'
              ? 'Location shared'
              : geo.status === 'locating'
                ? 'Locating…'
                : 'Use my location'}
          </button>
        )}
        {geo.status === 'denied' && (
          <span>Location declined — name your district in the question instead.</span>
        )}
        {voice.error && <span>Voice input failed: {voice.error}</span>}
        {messages.length > 0 && (
          <button type="button" onClick={reset} className="ml-auto hover:opacity-100">
            Clear chat
          </button>
        )}
      </div>
    </section>
  );
}
