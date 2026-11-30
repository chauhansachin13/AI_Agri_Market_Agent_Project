/**
 * The first letter of a name as a reader sees it: one grapheme rather than
 * one code unit, so a Hindi letter keeps its vowel sign.
 */
export function firstLetter(text) {
  const value = String(text || '');
  if (typeof Intl !== 'undefined' && Intl.Segmenter) {
    const segments = new Intl.Segmenter('hi', {
      granularity: 'grapheme',
    }).segment(value);
    return segments[Symbol.iterator]().next().value?.segment || '';
  }
  return value.slice(0, 1);
}
