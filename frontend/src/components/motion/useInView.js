import { useEffect, useState } from 'react';

/**
 * Whether an element is on screen. Used to pause decorative loops and to start
 * one-off effects only when someone can see them.
 *
 * Starts as `true`: if IntersectionObserver is missing, or never reports (a
 * background tab), the element behaves as if visible rather than frozen.
 */
export default function useInView(ref, { rootMargin = '120px', once = false } = {}) {
  const [inView, setInView] = useState(true);

  useEffect(() => {
    const node = ref.current;
    if (!node || typeof IntersectionObserver === 'undefined') return undefined;
    const observer = new IntersectionObserver(
      ([entry]) => {
        setInView(entry.isIntersecting);
        if (entry.isIntersecting && once) observer.disconnect();
      },
      { rootMargin },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [ref, rootMargin, once]);

  return inView;
}
