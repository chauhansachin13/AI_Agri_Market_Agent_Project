import { useSyncExternalStore } from 'react';

/**
 * Light or dark, chosen once and shared: the phone's top bar and the desktop
 * sidebar both have a switch, and either one changes the whole app. Stored on
 * this device; the first visit follows the system setting.
 */
const THEME_KEY = 'agri.theme';
const listeners = new Set();

function readTheme() {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    if (stored === 'light' || stored === 'dark') return stored;
  } catch {
    /* storage unavailable */
  }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function apply(theme) {
  document.documentElement.classList.toggle('dark', theme === 'dark');
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    /* the choice simply will not survive a reload */
  }
}

let current = typeof window === 'undefined' ? 'light' : readTheme();
if (typeof document !== 'undefined') apply(current);

export function setTheme(next) {
  if (next === current) return;
  // Fade the colours across for a moment instead of flashing them.
  const root = document.documentElement;
  root.classList.add('theme-fade');
  window.setTimeout(() => root.classList.remove('theme-fade'), 350);
  current = next;
  apply(next);
  listeners.forEach((listener) => listener());
}

function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export default function useTheme() {
  const theme = useSyncExternalStore(subscribe, () => current, () => current);
  return [theme, () => setTheme(theme === 'dark' ? 'light' : 'dark')];
}
