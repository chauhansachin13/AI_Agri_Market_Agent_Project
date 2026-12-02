import { useEffect, useRef, useState } from 'react';

function reducedMotion() {
  try {
    return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  } catch {
    return false;
  }
}

const easeOut = (t) => 1 - (1 - t) ** 3;

/**
 * A whole number that rolls to its new value when it changes, as a price
 * ticker does. The first value is shown as it is, unless `fromOnMount` asks
 * for a short count up to it. The exact value is always what is left on
 * screen: a timer settles it even if animation frames stop (a background
 * tab), and the roll lasts well under a second.
 */
export default function AnimatedNumber({ value, format = String, duration = 600, fromOnMount }) {
  const target = Number(value) || 0;
  const start = fromOnMount !== undefined ? Number(fromOnMount) : target;
  const [shown, setShown] = useState(start);
  const shownRef = useRef(start);

  useEffect(() => {
    const from = shownRef.current;
    if (from === target || reducedMotion() || typeof window.requestAnimationFrame !== 'function') {
      shownRef.current = target;
      setShown(target);
      return undefined;
    }
    let frame = 0;
    const began = performance.now();
    const step = (now) => {
      const progress = Math.min((now - began) / duration, 1);
      const next = from + (target - from) * easeOut(progress);
      shownRef.current = next;
      setShown(next);
      if (progress < 1) frame = window.requestAnimationFrame(step);
    };
    frame = window.requestAnimationFrame(step);
    const settle = window.setTimeout(() => {
      window.cancelAnimationFrame(frame);
      shownRef.current = target;
      setShown(target);
    }, duration + 150);
    return () => {
      window.cancelAnimationFrame(frame);
      window.clearTimeout(settle);
    };
  }, [target, duration]);

  return <span className="tabular-nums">{format(Math.round(shown))}</span>;
}
