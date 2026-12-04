import { useEffect, useState } from 'react';

import * as api from '../services/api.js';
import { useAuth } from '../context/AuthContext.jsx';

/**
 * Language picker (§6.3).
 *
 * Each language is listed in its own script — a Bhojpuri speaker looks for
 * "भोजपुरी", not "Bhojpuri". The list comes from the service so adding a
 * language server-side needs no frontend change.
 *
 * "Auto" is the default and sends no override, letting detection answer in
 * whatever language the question was actually asked in. Defaulting to a fixed
 * language instead would silently defeat the feature: a farmer typing Marathi
 * would be answered in Hindi purely because they never opened this menu.
 */

export const AUTO = 'auto';

export const LANGUAGE_OPTIONS = [
  { code: 'hi', name: 'हिंदी', english_name: 'Hindi' },
  { code: 'en', name: 'English', english_name: 'English' },
  { code: 'bho', name: 'भोजपुरी', english_name: 'Bhojpuri' },
  { code: 'mai', name: 'मैथिली', english_name: 'Maithili' },
  { code: 'mr', name: 'मराठी', english_name: 'Marathi' },
  { code: 'bn', name: 'বাংলা', english_name: 'Bengali' },
  { code: 'ta', name: 'தமிழ்', english_name: 'Tamil' },
];

export default function LanguageSwitcher({ compact = false, tone = 'light', fullWidth = false }) {
  const { language, setLanguage } = useAuth();
  const [languages, setLanguages] = useState(LANGUAGE_OPTIONS);

  useEffect(() => {
    let cancelled = false;
    api
      .supportedLanguages()
      .then((payload) => {
        if (!cancelled && payload?.languages?.length) setLanguages(payload.languages);
      })
      .catch(() => {
        /* the bundled list is a fine fallback */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <label className={compact ? 'text-xs' : 'block text-sm'} data-testid="language-switcher">
      <span className="sr-only">Answer language</span>
      <select
        className={
          tone === 'dark'
            ? // On the navy bar: a quiet control that still reads as one.
              `h-9 rounded-lg border border-white/25 bg-white/10 px-2 text-xs font-medium text-white focus:outline-none focus:ring-2 focus:ring-white/40 [&>option]:text-soil-900 ${
                fullWidth ? 'w-full' : ''
              }`
            : compact
              ? 'field px-2 py-1 text-xs'
              : 'field'
        }
        value={language}
        onChange={(event) => setLanguage(event.target.value)}
        aria-label="Answer language"
      >
        <option value={AUTO}>
          {compact ? 'भाषा · Auto' : 'अपने आप पहचानें · Detect automatically'}
        </option>
        {languages.map((option) => (
          <option key={option.code} value={option.code}>
            {option.name}
            {option.english_name && option.english_name !== option.name
              ? ` · ${option.english_name}`
              : ''}
          </option>
        ))}
      </select>
    </label>
  );
}
