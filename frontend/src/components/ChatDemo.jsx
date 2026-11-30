import { useEffect, useRef, useState } from 'react';

import useInView from './motion/useInView.js';
import useReducedMotion from './motion/useReducedMotion.js';

/**
 * A conversation that plays itself: a farmer asks, in a different language each
 * time, and the assistant answers. Every answer is the service's real answer to
 * that question (knowledge base, November 2026), not copywriting.
 *
 * With reduced motion, off screen, or before the first timer fires, it rests on
 * the first exchange, complete. Screen readers get one static description
 * instead of text that keeps changing under them.
 */
const SCENES = [
  {
    lang: 'hi',
    badge: 'हिंदी',
    question: 'इस साल गेहूं का MSP कितना है?',
    answer:
      '2026-27 के रबी विपणन सीजन के लिए गेहूं का न्यूनतम समर्थन मूल्य (MSP) 2585 रुपये प्रति क्विंटल है।',
    chips: [
      ['सरकारी · Official', 'official'],
      ['बेचूं या रुकूं?', 'follow'],
      ['आज का भाव', 'follow'],
    ],
  },
  {
    lang: 'ta',
    badge: 'தமிழ்',
    question: 'இந்த ஆண்டு நெல்லுக்கு ஆதரவு விலை என்ன?',
    answer:
      '2026-27 காரிஃப் சந்தைப் பருவத்திற்கான நெல் குறைந்தபட்ச ஆதரவு விலை (MSP) குவிண்டாலுக்கு 2441 ரூபாய்.',
    chips: [
      ['அரசு · Official', 'official'],
      ['விற்கலாமா?', 'follow'],
    ],
  },
  {
    lang: 'mr',
    badge: 'मराठी',
    question: 'कांदा जास्त दिवस कसा साठवावा?',
    answer:
      'तो हवेशीर चाळीत, जमिनीपासून उंचावर आणि कमी उंचीच्या थरात साठवा. उन्हाळ (रब्बी) कांदा अनेक महिने टिकतो.',
    chips: [
      ['संदर्भ · Reference', 'reference'],
      ['विकू की थांबू?', 'follow'],
    ],
  },
  {
    lang: 'bn',
    badge: 'বাংলা',
    question: 'আলু কখন সবচেয়ে সস্তা হয়?',
    answer:
      'আলু বাজারে সবচেয়ে বেশি আসে ফেব্রুয়ারি থেকে মার্চে। তখন দাম সাধারণত সবচেয়ে কম থাকে।',
    chips: [
      ['তথ্যসূত্র · Reference', 'reference'],
      ['বেচব না রাখব?', 'follow'],
    ],
  },
];

const CHIP_TONE = {
  official: 'chip-mandi',
  reference: 'chip-neutral',
  follow:
    'chip border border-mandi-600/30 bg-transparent text-mandi-800 dark:border-mandi-400/30 dark:text-mandi-200',
};

const TYPE_MS = 70;

// Typed a letter at a time as a reader sees letters: in Hindi or Tamil one
// "letter" is a cluster of code points (क्या is क्, या), and stepping by code
// point would draw broken conjuncts and render twice as often.
const segmenter =
  typeof Intl !== 'undefined' && Intl.Segmenter ? new Intl.Segmenter(undefined, { granularity: 'grapheme' }) : null;
const graphemes = (text) =>
  segmenter ? Array.from(segmenter.segment(text), (part) => part.segment) : Array.from(text);
const LETTERS = SCENES.map((scene) => graphemes(scene.question));
const THINK_MS = 1300;
const HOLD_MS = 4800;

function Thinking() {
  return (
    <div className="flex items-center gap-1.5 px-1 py-2" aria-hidden="true">
      {['🌾', '🧅', '🍅'].map((crop, index) => (
        <span
          key={crop}
          className="inline-block animate-crop-bounce text-base"
          style={{ animationDelay: `${index * 0.15}s` }}
        >
          {crop}
        </span>
      ))}
    </div>
  );
}

export default function ChatDemo() {
  const ref = useRef(null);
  const inView = useInView(ref, { rootMargin: '0px' });
  const reduced = useReducedMotion();
  const playing = inView && !reduced;

  // The resting state is a finished first exchange.
  const [scene, setScene] = useState(0);
  const [phase, setPhase] = useState('answer');
  const [typed, setTyped] = useState(LETTERS[0].length);

  useEffect(() => {
    if (!playing) return undefined;
    const current = SCENES[scene];
    let timer;
    if (phase === 'typing') {
      if (typed < LETTERS[scene].length) {
        timer = setTimeout(() => setTyped((count) => count + 1), TYPE_MS);
      } else {
        timer = setTimeout(() => setPhase('thinking'), 250);
      }
    } else if (phase === 'thinking') {
      timer = setTimeout(() => setPhase('answer'), THINK_MS);
    } else {
      timer = setTimeout(() => {
        setScene((index) => (index + 1) % SCENES.length);
        setTyped(0);
        setPhase('typing');
      }, HOLD_MS);
    }
    return () => clearTimeout(timer);
  }, [playing, scene, phase, typed]);

  const current = SCENES[scene];
  const question = LETTERS[scene].slice(0, typed).join('');

  return (
    <div ref={ref} className="surface relative overflow-hidden p-5 shadow-lift sm:p-6">
      <p className="sr-only">
        Example: a farmer asks in Hindi what the support price of wheat is this year, and the
        assistant answers that it is 2585 rupees a quintal for the 2026-27 rabi season, citing the
        government as its source. It answers in Tamil, Marathi and Bengali the same way.
      </p>

      <div aria-hidden="true">
        <header className="mb-4 flex items-center gap-3">
          <span className="relative flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-mandi-500 to-mandi-700 text-lg shadow-glow">
            🌾
            <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-[rgb(var(--surface))] bg-mandi-400" />
          </span>
          <div className="leading-tight">
            <p className="text-sm font-semibold">मंडी सहायक</p>
            <p className="muted text-2xs">Example · answers in your language</p>
          </div>
          <span
            key={current.badge}
            className="chip-harvest ml-auto animate-pop-in"
          >
            {current.badge}
          </span>
        </header>

        <div className="flex min-h-[15.5rem] flex-col gap-3 sm:min-h-[14rem]">
          <div className="flex justify-end">
            <p
              key={`q-${scene}`}
              lang={current.lang}
              className="max-w-[88%] origin-bottom-right animate-pop-in rounded-2xl rounded-br-md bg-mandi-600 px-4 py-2.5 text-sm text-white shadow-sm"
            >
              {question}
              {phase === 'typing' && (
                <span className="ml-0.5 inline-block h-4 w-0.5 translate-y-0.5 animate-pulse bg-white/80" />
              )}
            </p>
          </div>

          {phase === 'thinking' && <Thinking />}

          {phase === 'answer' && (
            <div
              key={`a-${scene}`}
              className="origin-bottom-left animate-pop-in rounded-2xl rounded-bl-md border bg-[rgb(var(--surface))] p-4 shadow-sm"
            >
              <p lang={current.lang} className="text-sm leading-relaxed">
                {current.answer}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {current.chips.map(([text, tone], index) => (
                  <span
                    key={text}
                    lang={current.lang}
                    className={`${CHIP_TONE[tone]} animate-pop-in`}
                    style={{ animationDelay: `${0.25 + index * 0.12}s` }}
                  >
                    {text}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="mt-4 flex items-center gap-2" role="presentation">
          {SCENES.map((item, index) => (
            <span
              key={item.badge}
              className={`h-1.5 rounded-full transition-all duration-500 ${
                index === scene ? 'w-6 bg-mandi-500' : 'w-1.5 bg-soil-300 dark:bg-soil-700'
              }`}
            />
          ))}
          <span className="muted ml-auto flex items-center gap-1.5 text-2xs">
            <span className="text-mandi-600" aria-hidden="true">✓</span>
            Every figure traced to its source
          </span>
        </div>
      </div>
    </div>
  );
}
