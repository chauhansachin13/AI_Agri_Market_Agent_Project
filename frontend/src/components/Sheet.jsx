import { useCallback, useEffect, useRef, useState } from 'react';

import Icon from './Icon.jsx';

// How far the sheet must be pulled down, or how fast, for letting go to close it.
const DISMISS_DISTANCE = 96;
const DISMISS_SPEED = 0.6; // px per ms
const EXIT_MS = 220;

/**
 * A bottom sheet, as an Android app opens details: it slides up over the page
 * on a phone and settles in the middle on a wide screen. On a phone it can be
 * pulled down by its handle to close, the way a native sheet can. The page
 * underneath stays where it was, so closing the sheet loses nothing.
 */
export default function Sheet({ title, onClose, children, testId }) {
  const panel = useRef(null);
  // The latest close handler, read when the exit has played. Depending on it
  // instead would rerun the effect on every keystroke in the sheet and pull
  // focus out of the field being typed in.
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });
  const [closing, setClosing] = useState(false);
  const closingRef = useRef(false);
  const drag = useRef(null);

  // Play the exit, then let the page remove the sheet.
  const requestClose = useCallback(() => {
    if (closingRef.current) return;
    closingRef.current = true;
    setClosing(true);
    window.setTimeout(() => close.current(), EXIT_MS);
  }, []);

  useEffect(() => {
    const opener = document.activeElement;
    const onKey = (event) => {
      if (event.key === 'Escape') requestClose();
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
  }, [requestClose]);

  const onPointerDown = (event) => {
    if (closingRef.current || window.matchMedia?.('(min-width: 1024px)').matches) return;
    if (event.target instanceof Element && event.target.closest('button')) return;
    drag.current = { y: event.clientY, dy: 0, at: performance.now() };
    event.currentTarget.setPointerCapture?.(event.pointerId);
  };

  const onPointerMove = (event) => {
    if (!drag.current || !panel.current) return;
    const dy = Math.max(0, event.clientY - drag.current.y);
    drag.current.dy = dy;
    panel.current.style.transition = 'none';
    panel.current.style.transform = `translateY(${dy}px)`;
  };

  const onPointerUp = () => {
    const state = drag.current;
    drag.current = null;
    if (!state || !panel.current) return;
    const speed = state.dy / Math.max(performance.now() - state.at, 1);
    if (state.dy > DISMISS_DISTANCE || (state.dy > 24 && speed > DISMISS_SPEED)) {
      requestClose(); // the exit animation carries on from where the finger left it
      return;
    }
    panel.current.style.transition = 'transform 0.28s cubic-bezier(0.05, 0.7, 0.1, 1)';
    panel.current.style.transform = '';
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center lg:items-center lg:p-6">
      <div
        aria-hidden="true"
        data-closing={closing || undefined}
        className="sheet-scrim absolute inset-0 bg-black/40"
        onClick={requestClose}
      />
      <section
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby="sheet-title"
        tabIndex={-1}
        data-testid={testId}
        data-closing={closing || undefined}
        className="sheet-panel relative max-h-[85vh] w-full overflow-y-auto rounded-t-2xl bg-[rgb(var(--surface))] px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-3 shadow-lift outline-none lg:max-w-lg lg:rounded-2xl lg:pt-5"
      >
        {/* The handle and the title are where the sheet is pulled from. */}
        <div
          className="touch-none select-none lg:touch-auto lg:select-auto"
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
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
              onClick={requestClose}
              aria-label="Close · बंद करें"
              title="Close · बंद करें"
              className="ripple -mr-2 -mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-soil-500 hover:bg-soil-100 dark:hover:bg-white/10"
            >
              <Icon name="close" />
            </button>
          </header>
        </div>
        {children}
      </section>
    </div>
  );
}
