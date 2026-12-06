import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

import Icon from '../components/Icon.jsx';

/**
 * The snackbar: a short line that rises above the bottom bar to confirm what
 * just happened ("Alert added") and goes away on its own, as Android does.
 * Outside a provider the hook is a no-op, so a page works without one.
 */
const SnackbarContext = createContext({ show: () => {} });

const VISIBLE_MS = 3200;
const LEAVE_MS = 220;

export function SnackbarProvider({ children }) {
  const [note, setNote] = useState(null);
  const [leaving, setLeaving] = useState(false);
  const timers = useRef([]);

  const clear = () => {
    timers.current.forEach((id) => window.clearTimeout(id));
    timers.current = [];
  };

  const show = useCallback((text, { tone = 'done' } = {}) => {
    clear();
    setLeaving(false);
    setNote({ text, tone, id: Date.now() });
    timers.current.push(
      window.setTimeout(() => setLeaving(true), VISIBLE_MS),
      window.setTimeout(() => setNote(null), VISIBLE_MS + LEAVE_MS),
    );
  }, []);

  useEffect(() => clear, []);

  return (
    <SnackbarContext.Provider value={{ show }}>
      {children}
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed inset-x-3 bottom-[calc(5.25rem+env(safe-area-inset-bottom))] z-50 flex justify-center lg:bottom-6 lg:left-[6.5rem] lg:right-auto lg:justify-start xl:left-[16.5rem]"
      >
        {note && (
          <p
            key={note.id}
            data-leaving={leaving || undefined}
            className="snackbar pointer-events-auto flex max-w-md items-center gap-2.5 rounded-xl bg-navy-900 px-4 py-3 text-sm text-white shadow-lift dark:bg-white dark:text-navy-900"
          >
            <Icon
              name={note.tone === 'error' ? 'alert' : 'checkCircle'}
              className={`h-5 w-5 shrink-0 ${note.tone === 'error' ? 'text-red-300 dark:text-red-600' : 'text-mandi-300 dark:text-mandi-600'}`}
            />
            <span>{note.text}</span>
          </p>
        )}
      </div>
    </SnackbarContext.Provider>
  );
}

export function useSnackbar() {
  return useContext(SnackbarContext);
}
