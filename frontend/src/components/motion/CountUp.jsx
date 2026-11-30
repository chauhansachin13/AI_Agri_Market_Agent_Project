import { useEffect, useRef, useState } from 'react';

import useReducedMotion from './useReducedMotion.js';

const easeOut = (t) => 1 - (1 - t) ** 3;

/**
 * A number that counts up to its value the first time it is seen.
 *
 * The real value is what renders first and what stays if anything goes wrong:
 * the count only starts from zero inside an animation frame, so a tab that
 * never paints (or a reader who asked for less motion) sees the true figure,
 * never a frozen 0.
 */
export default function CountUp({ value, duration = 1100, format = (n) => String(n), className }) {
  const target = Number(value) || 0;
  const [shown, setShown] = useState(target);
  const ref = useRef(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    setShown(target);
    const node = ref.current;
    if (reduced || !node || target === 0 || typeof IntersectionObserver === 'undefined') {
      return undefined;
    }
    let frame = 0;
    let start = 0;
    const tick = (now) => {
      if (!start) start = now;
      const progress = Math.min((now - start) / duration, 1);
      setShown(Math.round(target * easeOut(progress)));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      frame = requestAnimationFrame(tick);
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [target, duration, reduced]);

  return (
    <span ref={ref} className={className}>
      {/* Screen readers get the real figure once, not every intermediate one. */}
      <span aria-hidden="true">{format(shown)}</span>
      <span className="sr-only">{format(target)}</span>
    </span>
  );
}
