import { useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { useQuery } from '../context/QueryContext.jsx';
import { overrideFor, questionsAbout } from '../data/askAbout.js';

/**
 * Under a price board or a trend: the next things most people want to know
 * about it, one tap away. A tap asks the assistant and opens the chat.
 */
export default function AskChips({ crop, cropHi, place, limit = 4, className = '' }) {
  const { language } = useAuth();
  const { ask } = useQuery();
  const navigate = useNavigate();
  const questions = questionsAbout({ crop, cropHi, place, language }).slice(0, limit);

  const go = (question) => {
    ask(question, { languageOverride: overrideFor(language) });
    navigate('/chat');
  };

  return (
    <section
      aria-label="Ask about these prices · इन भावों के बारे में पूछें"
      className={`print:hidden ${className}`}
      data-testid="ask-chips"
    >
      <p className="muted mb-2 px-1 text-xs">
        Ask the assistant · <span lang="hi">सहायक से पूछें</span>
      </p>
      <ul className="flex flex-wrap gap-2">
        {questions.map((question) => (
          <li key={question}>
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
    </section>
  );
}
