/**
 * The Android tap ripple, for every button and tappable row.
 *
 * One listener on the document, so no component has to wire it up: a press
 * on anything with the `btn` or `ripple` class (or `data-ripple`) grows a
 * circle of the text colour from the finger and fades it. The circle sits
 * behind the content (see `.ripple-ink`), so it never hides a word, and it is
 * removed as soon as it has played.
 */

const HOSTS = '.btn, .ripple, [data-ripple]';

function reducedMotion() {
  try {
    return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  } catch {
    return false;
  }
}

export function installRipple(root = document) {
  const onPointerDown = (event) => {
    if (event.button !== 0 || reducedMotion()) return;
    const host = event.target instanceof Element ? event.target.closest(HOSTS) : null;
    if (!host || host.disabled || host.getAttribute('aria-disabled') === 'true') return;

    const rect = host.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height) * 2.2;
    const ink = document.createElement('span');
    ink.className = 'ripple-ink';
    ink.setAttribute('aria-hidden', 'true');
    ink.style.width = `${size}px`;
    ink.style.height = `${size}px`;
    ink.style.left = `${event.clientX - rect.left - size / 2}px`;
    ink.style.top = `${event.clientY - rect.top - size / 2}px`;
    host.appendChild(ink);

    const remove = () => ink.remove();
    ink.addEventListener('animationend', remove, { once: true });
    window.setTimeout(remove, 900); // in case the animation never ends
  };

  root.addEventListener('pointerdown', onPointerDown, { passive: true });
  return () => root.removeEventListener('pointerdown', onPointerDown);
}
