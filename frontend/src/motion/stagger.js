/**
 * The delay for the n-th item of a list that rises in, so a list arrives as a
 * quick cascade rather than all at once. Capped, so a long list is never left
 * waiting: the tenth row and the fortieth start together.
 */
export function stagger(index, step = 45, max = 8) {
  return { animationDelay: `${Math.min(Math.max(index, 0), max) * step}ms` };
}
