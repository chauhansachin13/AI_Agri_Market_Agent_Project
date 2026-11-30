/**
 * Pointer-driven card effects, for mice and trackpads only: on a touch screen
 * there is no hover to follow, and tilting under a finger feels broken.
 */
const finePointer = () =>
  typeof window !== 'undefined' && window.matchMedia?.('(hover: hover) and (pointer: fine)').matches;

/** Moves the `.spotlight` light to where the pointer is. */
export function trackSpotlight(event) {
  const rect = event.currentTarget.getBoundingClientRect();
  event.currentTarget.style.setProperty('--mx', `${event.clientX - rect.left}px`);
  event.currentTarget.style.setProperty('--my', `${event.clientY - rect.top}px`);
}

/** Tilts a card a few degrees toward the pointer, like a print held up to light. */
export function tiltCard(event, strength = 6) {
  if (!finePointer()) return;
  const node = event.currentTarget;
  const rect = node.getBoundingClientRect();
  const x = (event.clientX - rect.left) / rect.width - 0.5;
  const y = (event.clientY - rect.top) / rect.height - 0.5;
  node.style.transform = `perspective(900px) rotateX(${(-y * strength).toFixed(2)}deg) rotateY(${(x * strength).toFixed(2)}deg) translateY(-2px)`;
  trackSpotlight(event);
}

export function resetTilt(event) {
  event.currentTarget.style.transform = '';
}
