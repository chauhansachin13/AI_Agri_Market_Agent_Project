import { useEffect, useRef } from 'react';

import Icon from './Icon.jsx';

/**
 * A bottom sheet, as an Android app opens details: it slides over the page
 * from the bottom on a phone and sits in the middle on a wide screen. The page
 * underneath stays where it was, so closing the sheet loses nothing.
 */
export default function Sheet({ title, onClose, children, testId }) {
  const panel = useRef(null);
  // The latest close handler, read when Escape is pressed. Depending on it
  // instead would rerun the effect on every keystroke in the sheet and pull
  // focus out of the field being typed in.
  const close = useRef(onClose);
  close.current = onClose;

  useEffect(() => {
    const opener = document.activeElement;
    const onKey = (event) => {
      if (event.key === 'Escape') close.current();
    };
    document.addEventListener('keydown', onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    panel.current?.focus();
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = overflow;
      // Back to the button that opened it, so a keyboard user keeps their place.
      if (opener && typeof opener.focus === 'function') opener.focus();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center lg:items-center lg:p-6">
      <div aria-hidden="true" className="absolute inset-0 bg-black/40" onClick={onClose} />
      <section
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby="sheet-title"
        tabIndex={-1}
        data-testid={testId}
        className="relative max-h-[85vh] w-full overflow-y-auto rounded-t-2xl bg-[rgb(var(--surface))] px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-3 shadow-lift outline-none lg:max-w-lg lg:rounded-2xl lg:pt-5"
      >
        <span
          aria-hidden="true"
          className="mx-auto mb-3 block h-1 w-10 rounded-full bg-soil-300 dark:bg-soil-600 lg:hidden"
        />
        <header className="flex items-start gap-3">
          <h2 id="sheet-title" className="min-w-0 flex-1 text-lg">
            {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close · बंद करें"
            className="-mr-2 -mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-soil-500 hover:bg-soil-100 dark:hover:bg-white/10"
          >
            <Icon name="close" />
          </button>
        </header>
        {children}
      </section>
    </div>
  );
}
