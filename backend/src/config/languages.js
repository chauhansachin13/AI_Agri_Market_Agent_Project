/**
 * Answer languages an account can prefer.
 *
 * 'auto' — the default — sends no override, so each question is answered in
 * the language it was asked in. Storing 'hi' for every new account (as the
 * hi/en-only version did) answered a Tamil or Marathi farmer in Hindi until
 * they found the setting.
 */
export const ANSWER_LANGUAGES = ['auto', 'hi', 'en', 'bho', 'mai', 'mr', 'bn', 'ta'];

export const DEFAULT_ANSWER_LANGUAGE = 'auto';

export function isAnswerLanguage(code) {
  return ANSWER_LANGUAGES.includes(code);
}
