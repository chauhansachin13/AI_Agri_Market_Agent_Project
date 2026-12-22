/**
 * Offline support (public/sw.js), started so it never competes with the page
 * the farmer opened. The worker is registered once the page has loaded; the
 * other pages' code is fetched for offline use a few seconds later, when the
 * browser is idle, and not at all on a 2G or data-saver connection, where
 * every byte costs the farmer time or money.
 */

// How long after load the worker is asked to fetch the other pages' code.
export const PRECACHE_DELAY_MS = 4000;

/** True when the browser says the farmer is saving data or on 2G. */
export function savesData(connection) {
  if (!connection) return false; // the browser cannot say: assume not
  return Boolean(connection.saveData) || /(^|-)2g$/.test(connection.effectiveType || '');
}

function whenIdle(callback) {
  if (typeof window.requestIdleCallback === 'function') {
    window.requestIdleCallback(callback, { timeout: 10000 });
  } else {
    callback();
  }
}

function askForPrecache() {
  if (savesData(navigator.connection)) return;
  navigator.serviceWorker.ready.then((registration) => {
    registration.active?.postMessage({ type: 'precache' });
  });
}

export function registerServiceWorker(production = import.meta.env.PROD) {
  if (!('serviceWorker' in navigator)) return;

  if (!production) {
    // A worker left behind by a production build on the same port would keep
    // serving that build's cached shell over the dev server's modules.
    navigator.serviceWorker.getRegistrations().then((registrations) => {
      registrations.forEach((registration) => registration.unregister());
    });
    return;
  }

  const start = () => {
    // Failure is non-fatal: the app works online without it, it only adds
    // offline support.
    navigator.serviceWorker.register('/sw.js').catch(() => {});
    window.setTimeout(() => whenIdle(askForPrecache), PRECACHE_DELAY_MS);
  };
  if (document.readyState === 'complete') start();
  else window.addEventListener('load', start, { once: true });
}
