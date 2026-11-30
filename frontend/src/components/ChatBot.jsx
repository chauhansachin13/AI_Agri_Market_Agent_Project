import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';

import { useAuth } from '../context/AuthContext.jsx';
import { useQuery } from '../context/QueryContext.jsx';
import useCatalog from '../hooks/useCatalog.js';
import { useLocation } from '../hooks/useLocation.js';
import { useVoice } from '../hooks/useVoice.js';
import ConfidenceBar from './ConfidenceBar.jsx';

// Recognition tags per language. Bhojpuri and Maithili have no dedicated
// recogniser, so they borrow Hindi — imperfect, and better than nothing.
const SPEECH_TAGS = {
  en: 'en-IN', hi: 'hi-IN', bho: 'hi-IN', mai: 'hi-IN',
  mr: 'mr-IN', bn: 'bn-IN', ta: 'ta-IN',
};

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
  about: { en: 'Talking about', hi: 'बात हो रही है', mr: 'विषय', bn: 'বিষয়', ta: 'பேசுவது' },
  forget: {
    en: 'Start a new topic', hi: 'नया विषय शुरू करें', mr: 'नवा विषय', bn: 'নতুন বিষয়',
    ta: 'புதிய தலைப்பு',
  },
};

export const word = (key, language) =>
  WORDS[key][language] || WORDS[key][language === 'bho' || language === 'mai' ? 'hi' : 'en'];

// One tap asks the question. Each language gets questions about its own
// region's crops and mandis; Bhojpuri and Maithili use the Hindi set.
const SUGGESTIONS = {
  en: [
    'What is the tomato price in Bihar?',
    'Should I sell onions now or wait?',
    'What is the MSP of wheat this year?',
    'How do I store onions so they do not rot?',
    'Who is buying wheat near Patna?',
    'What will the weather be in Patna this week?',
  ],
  hi: [
    'बिहार में टमाटर का क्या रेट है?',
    'क्या मुझे अभी प्याज बेच देना चाहिए?',
    'इस साल गेहूं का MSP कितना है?',
    'प्याज को सड़ने से कैसे बचाएं?',
    'पटना के पास गेहूं कौन खरीद रहा है?',
    'इस हफ्ते पटना में मौसम कैसा रहेगा?',
  ],
  mr: [
    'नाशिकमध्ये कांद्याचा भाव काय आहे?',
    'कांदा आता विकू की थांबू?',
    'यंदा सोयाबीनचा हमीभाव किती आहे?',
    'कांदा जास्त दिवस कसा साठवावा?',
    'नाशिकमध्ये कांदा कोण खरेदी करतो?',
    'या आठवड्यात पुण्यात हवामान कसे राहील?',
  ],
  bn: [
    'হুগলিতে আলুর দাম কত?',
    'আলু এখন বিক্রি করব নাকি অপেক্ষা করব?',
    'এ বছর ধানের এমএসপি কত?',
    'আলু কীভাবে রাখব যাতে নষ্ট না হয়?',
    'বর্ধমানে ধান কে কিনছে?',
    'এই সপ্তাহে কলকাতায় আবহাওয়া কেমন থাকবে?',
  ],
  ta: [
    'கோயம்புத்தூரில் தக்காளி விலை என்ன?',
    'இப்போது வெங்காயம் விற்கலாமா, காத்திருக்கலாமா?',
    'இந்த ஆண்டு நெல்லுக்கு ஆதரவு விலை என்ன?',
    'வெங்காயம் அழுகாமல் எப்படி சேமிப்பது?',
    'தஞ்சாவூரில் நெல் யார் வாங்குகிறார்கள்?',
    'இந்த வாரம் மதுரையில் வானிலை எப்படி இருக்கும்?',
  ],
};

const suggestionsFor = (language) =>
  SUGGESTIONS[language] || SUGGESTIONS[language === 'en' ? 'en' : 'hi'];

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
    <details className="mt-3 rounded-xl border border-black/5 px-3 py-2 text-xs dark:border-white/10">
      <summary className="cursor-pointer select-none font-medium opacity-80">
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
                  className="underline underline-offset-2 hover:opacity-100"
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
      <p className="muted mb-1.5 text-2xs font-semibold uppercase tracking-wide">{label}</p>
      <div className="flex flex-wrap gap-2">
        {items.map((item, index) => (
          <button
            key={item.key}
            type="button"
            disabled={disabled}
            onClick={() => onPick(item.query)}
            style={{ animationDelay: `${120 + index * 70}ms` }}
            className="animate-pop-in rounded-full border border-mandi-600/30 bg-mandi-50 px-3 py-1.5 text-xs font-medium text-mandi-800 transition hover:-translate-y-0.5 hover:bg-mandi-100 hover:shadow-sm active:scale-95 disabled:opacity-50 dark:border-mandi-400/30 dark:bg-mandi-500/10 dark:text-mandi-200 dark:hover:bg-mandi-500/20"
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
  price: '💰',
  others: '🏪',
  advice: '🧭',
  forecast: '🔮',
  season: '📅',
  buyers: '🤝',
  knowledge: '📘',
  msp_compare: '⚖️',
  weather: '🌦️',
  overview: '📋',
  clarify: '❓',
  help: '💡',
  none: '🔎',
};
const TREND_ICON = { upward: '📈', downward: '📉' };

// Dates stay plain; every other figure is what a farmer scans for.
const FIGURE = /(\d{4}-\d{2}-\d{2})|(\d[\d,]*(?:\.\d+)?)/g;

export function Figures({ text }) {
  const out = [];
  let last = 0;
  for (const match of String(text).matchAll(FIGURE)) {
    if (match.index > last) out.push(String(text).slice(last, match.index));
    out.push(
      match[2] ? (
        <strong key={match.index} className="font-semibold text-mandi-700 dark:text-mandi-300">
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

/** The answer laid out by what each sentence is, rising in one after another. */
function AnswerParts({ parts, language, trend }) {
  const main = parts.filter((part) => part.kind !== 'note');
  const notes = parts.filter((part) => part.kind === 'note');
  return (
    <div lang={language} className="space-y-2 text-sm leading-relaxed">
      {main.map((part, index) => (
        <p
          key={index}
          className={`flex animate-pop-in gap-2.5 ${
            part.kind === 'advice'
              ? 'rounded-xl bg-mandi-50 px-3 py-2 ring-1 ring-inset ring-mandi-500/15 dark:bg-mandi-500/10'
              : ''
          }`}
          style={{ animationDelay: `${index * 90}ms` }}
        >
          <span aria-hidden="true" className="shrink-0">
            {part.kind === 'trend' ? TREND_ICON[trend] || '➖' : PART_ICON[part.kind] || '•'}
          </span>
          <span className="min-w-0 break-words">
            <Figures text={part.text} />
          </span>
        </p>
      ))}
      {notes.map((part, index) => (
        <p key={`note-${index}`} className="muted flex gap-2.5 text-xs">
          <span aria-hidden="true" className="shrink-0">ℹ️</span>
          <span className="min-w-0 break-words">{part.text}</span>
        </p>
      ))}
    </div>
  );
}

const SPARKS = Array.from({ length: 8 }, (_, i) => {
  const angle = (i / 8) * Math.PI * 2;
  return { x: Math.cos(angle) * 26, y: Math.sin(angle) * 18 };
});

/** SELL lands with a small burst of sparks; WAIT turns an hourglass. */
function Verdict({ sell }) {
  return (
    <span className="relative inline-flex">
      {sell &&
        SPARKS.map((spark, index) => (
          <span
            key={index}
            aria-hidden="true"
            className="pointer-events-none absolute left-1/2 top-1/2 h-1.5 w-1.5 animate-burst rounded-full bg-harvest-400"
            style={{ '--bx': `${spark.x}px`, '--by': `${spark.y}px`, animationDelay: '0.25s' }}
          />
        ))}
      <span
        className={`chip relative animate-pop-in ${sell ? 'bg-mandi-600 text-white' : 'bg-amber-500 text-white'}`}
      >
        {!sell && (
          <span aria-hidden="true" className="inline-block animate-flip-glass">
            ⏳
          </span>
        )}
        {sell ? 'बेचें · SELL' : 'रुकें · WAIT'}
      </span>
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
    <div className="glass min-w-0 max-w-[92%] origin-bottom-left animate-pop-in p-4 sm:max-w-[85%]">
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
            className="mt-2 text-xs font-medium text-mandi-700 underline-offset-2 hover:underline dark:text-mandi-300"
          >
            {showAlternate
              ? 'Hide translation'
              : shown === 'en'
                ? 'हिंदी में देखें'
                : 'Show in English'}
          </button>
          <AnimatePresence>
            {showAlternate && (
              <motion.p
                lang={shown === 'en' ? 'hi' : 'en'}
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-2 border-t border-black/10 pt-2 text-sm opacity-80 dark:border-white/10"
              >
                {alternate}
              </motion.p>
            )}
          </AnimatePresence>
        </>
      )}

      {interactive && (
        <>
          <Chips label={word('crops', shown)} items={cropChoices} onPick={onAsk} disabled={pending} />
          {clarification?.need === 'place' && geo.supported && geo.status !== 'ready' && (
            <button type="button" onClick={geo.request} className="btn-subtle mt-3 text-xs">
              📍 {word('locate', shown)}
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
          className="ml-auto text-xs opacity-70 hover:opacity-100"
          aria-label="Listen to this answer"
        >
          🔊 {word('listen', shown)}
        </button>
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
    <section className="flex h-full flex-col" data-testid="chatbot">
      <div className="flex-1 space-y-4 overflow-y-auto p-1" role="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="surface animate-pop-in p-5">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <span aria-hidden="true" className="inline-block animate-float text-2xl">🙏</span>
              नमस्ते! मैं आपका मंडी सहायक हूँ।
            </h2>
            <p className="muted mt-1 text-sm">
              Ask about mandi prices, MSP, the best month to sell, storage, buyers or the
              weather — in any of seven languages. Tap a question to try it.
            </p>
            <ul className="mt-4 grid gap-2 sm:grid-cols-2">
              {suggestionsFor(language === 'auto' ? 'hi' : language).map((suggestion, index) => (
                <li
                  key={suggestion}
                  className="animate-pop-in"
                  style={{ animationDelay: `${80 + index * 60}ms` }}
                >
                  <button
                    type="button"
                    onClick={() => send(suggestion)}
                    disabled={pending}
                    className="group flex w-full items-center gap-2 rounded-xl border border-mandi-600/20 px-3 py-2 text-left text-sm transition hover:-translate-y-0.5 hover:border-mandi-500/40 hover:bg-mandi-50 hover:shadow-sm dark:hover:bg-white/5"
                  >
                    <span className="flex-1">{suggestion}</span>
                    <span
                      aria-hidden="true"
                      className="text-mandi-600 opacity-0 transition-all duration-300 group-hover:translate-x-0.5 group-hover:opacity-100"
                    >
                      →
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {messages.map((message, index) => {
          if (message.role === 'farmer') {
            return (
              <div key={index} className="flex justify-end">
                <p className="max-w-[80%] origin-bottom-right animate-pop-in break-words rounded-2xl rounded-br-md bg-gradient-to-br from-mandi-500 to-mandi-700 px-4 py-2.5 text-sm text-white shadow-sm">
                  {message.text}
                </p>
              </div>
            );
          }
          if (message.role === 'error') {
            return (
              <div key={index} className="flex justify-start">
                <p className="max-w-[85%] origin-bottom-left animate-pop-in rounded-2xl bg-red-100 px-4 py-2.5 text-sm text-red-900 dark:bg-red-900/30 dark:text-red-200">
                  {message.text}
                </p>
              </div>
            );
          }
          return (
            <div key={index} className="flex justify-start">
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
            className="flex w-fit origin-bottom-left animate-pop-in items-center gap-2 rounded-2xl rounded-bl-md border bg-[rgb(var(--surface))] px-3 py-2 text-sm"
            data-testid="thinking"
          >
            {['🌾', '🧅', '🍅'].map((crop, index) => (
              <span
                key={crop}
                aria-hidden="true"
                className="inline-block animate-crop-bounce"
                style={{ animationDelay: `${index * 0.15}s` }}
              >
                {crop}
              </span>
            ))}
            <span className="muted">सोच रहा हूँ…</span>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {topic.length > 0 && (
        <div key={topic.join('|')} className="mt-3 flex animate-pop-in items-center gap-2 text-xs" data-testid="topic">
          <span className="muted">{word('about', shown)}:</span>
          <span className="chip-mandi">{topic.join(' · ')}</span>
          <button
            type="button"
            onClick={forget}
            className="muted rounded-full px-1.5 hover:opacity-100"
            aria-label={word('forget', shown)}
            title={word('forget', shown)}
          >
            ✕
          </button>
        </div>
      )}

      <form onSubmit={submit} className="mt-3 flex items-end gap-2">
        <label className="sr-only" htmlFor="chat-input">
          Ask a question about mandi prices
        </label>
        <input
          id="chat-input"
          className="field"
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
            className={`btn relative ${voice.listening ? 'bg-red-600 text-white' : 'btn-ghost'}`}
            aria-pressed={voice.listening}
            aria-label={voice.listening ? 'Stop listening' : 'Speak your question'}
            title={voice.listening ? 'Stop' : 'Speak'}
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
            <span className="relative">{voice.listening ? '⏹' : '🎤'}</span>
          </button>
        )}

        <button type="submit" className="btn-primary shine-on-hover group" disabled={pending || !draft.trim()}>
          {pending ? '…' : 'भेजें'}
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            className="h-4 w-4 transition-transform duration-300 group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:-rotate-12"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M22 2 11 13" />
            <path d="M22 2 15 22l-4-9-9-4 20-7z" />
          </svg>
        </button>
      </form>

      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs opacity-60">
        {geo.supported && (
          <button type="button" onClick={geo.request} className="hover:opacity-100">
            📍{' '}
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
