import { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { useQuery } from '../context/QueryContext.jsx';
import { TITLES } from '../data/nav.js';
import { suggestionsFor } from '../data/questions.js';
import Icon from './Icon.jsx';
import LanguageSwitcher from './LanguageSwitcher.jsx';

// How many earlier questions the box offers again.
const RECENT = 5;

// Keys typed into a field are the farmer's, never a shortcut.
function isTyping(target) {
  if (!(target instanceof HTMLElement)) return false;
  return (
    ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable
  );
}

/**
 * The top of the page on a wide screen: where you are, one box to ask
 * anything from any page, and the language answers come in. "/" puts the
 * cursor in the box, as on most desktop web apps; on the chat page it goes to
 * the chat's own box instead. The box also offers, the way a browser does,
 * the questions asked earlier and a few worth trying.
 */
export default function TopBar() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { ask, messages = [] } = useQuery();
  const { language } = useAuth();
  const [draft, setDraft] = useState('');
  const field = useRef(null);
  const title = TITLES[pathname] || TITLES['/'];
  const onChat = pathname === '/chat';

  const ideas = useMemo(() => {
    const seen = new Set();
    const recent = [];
    for (let index = messages.length - 1; index >= 0 && recent.length < RECENT; index -= 1) {
      const message = messages[index];
      if (message.role !== 'farmer' || seen.has(message.text)) continue;
      seen.add(message.text);
      recent.push(message.text);
    }
    const worthTrying = suggestionsFor(language === 'auto' ? 'hi' : language).filter(
      (question) => !seen.has(question),
    );
    return [...recent, ...worthTrying];
  }, [messages, language]);

  useEffect(() => {
    const onKey = (event) => {
      if (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey) return;
      if (isTyping(event.target)) return;
      const target = onChat ? document.getElementById('chat-input') : field.current;
      if (!target || target.offsetParent === null) return; // hidden on this screen
      event.preventDefault();
      target.focus();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onChat]);

  const submit = (event) => {
    event.preventDefault();
    const question = draft.trim();
    if (!question) return;
    ask(question, { languageOverride: language === 'auto' ? undefined : language });
    setDraft('');
    field.current?.blur();
    navigate('/chat');
  };

  return (
    <header className="sticky top-0 z-30 hidden h-16 shrink-0 items-center gap-4 border-b bg-[rgb(var(--surface))] px-6 lg:flex">
      <div className="min-w-0 leading-tight">
        <p className="truncate text-lg font-semibold">{title.en}</p>
        <p lang="hi" className="muted truncate text-xs">
          {title.hi}
        </p>
      </div>

      {onChat ? (
        <p className="muted ml-auto text-xs">
          Press <kbd className="rounded border px-1.5 font-sans">/</kbd> to type a question ·{' '}
          <span lang="hi">सवाल लिखने के लिए / दबाएँ</span>
        </p>
      ) : (
        <form
          role="search"
          onSubmit={submit}
          className="ml-auto flex w-full max-w-md items-center gap-2 rounded-xl border bg-soil-50 px-3 transition-colors focus-within:border-navy-500 focus-within:bg-[rgb(var(--surface))] dark:bg-white/[0.04]"
        >
          <Icon name="search" className="h-4 w-4 shrink-0 text-soil-400" />
          <label htmlFor="global-ask" className="sr-only">
            Ask anything · कुछ भी पूछें
          </label>
          <input
            id="global-ask"
            ref={field}
            list="ask-ideas"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') event.currentTarget.blur();
            }}
            placeholder="Ask about a crop, mandi or MSP · कुछ भी पूछें"
            autoComplete="off"
            className="h-10 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-soil-400"
          />
          <datalist id="ask-ideas">
            {ideas.map((question) => (
              <option key={question} value={question} />
            ))}
          </datalist>
          <kbd
            aria-hidden="true"
            title="Press / to ask from anywhere"
            className="shrink-0 rounded border bg-[rgb(var(--surface))] px-1.5 font-sans text-xs text-soil-500"
          >
            /
          </kbd>
        </form>
      )}

      {/* The answer language, beside where the questions are asked. */}
      <div className="flex shrink-0 items-center gap-1.5" title="Answer language · जवाब की भाषा">
        <Icon name="globe" className="h-4 w-4 text-soil-400" />
        <LanguageSwitcher compact />
      </div>
    </header>
  );
}
