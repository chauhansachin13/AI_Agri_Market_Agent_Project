import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { PRECACHE_DELAY_MS, registerServiceWorker, savesData } from '../serviceWorker.js';

// jsdom has no service workers, no network information and no idle
// callbacks; each test gives the page what the phone under test would have.
function phone({ connection, idle = true } = {}) {
  const worker = { postMessage: vi.fn() };
  const container = {
    register: vi.fn(() => Promise.resolve({})),
    ready: Promise.resolve({ active: worker }),
    getRegistrations: vi.fn(() => Promise.resolve([])),
  };
  Object.defineProperty(navigator, 'serviceWorker', { value: container, configurable: true });
  Object.defineProperty(navigator, 'connection', { value: connection, configurable: true });
  const idleCallbacks = [];
  if (idle) window.requestIdleCallback = vi.fn((callback) => idleCallbacks.push(callback));
  return { container, worker, idleCallbacks };
}

function pageState(readyState) {
  Object.defineProperty(document, 'readyState', { value: readyState, configurable: true });
}

beforeEach(() => {
  vi.useFakeTimers();
  pageState('loading');
});

afterEach(() => {
  vi.useRealTimers();
  delete navigator.serviceWorker;
  delete navigator.connection;
  delete window.requestIdleCallback;
  delete document.readyState;
});

describe('the offline worker', () => {
  it('is registered only once the page has loaded', () => {
    const { container } = phone();
    registerServiceWorker(true);
    expect(container.register).not.toHaveBeenCalled();
    window.dispatchEvent(new Event('load'));
    expect(container.register).toHaveBeenCalledWith('/sw.js');
  });

  it('is asked for the other pages a few seconds after load, once the page is idle', async () => {
    const { worker, idleCallbacks } = phone({ connection: { effectiveType: '4g', saveData: false } });
    registerServiceWorker(true);
    window.dispatchEvent(new Event('load'));

    await vi.advanceTimersByTimeAsync(PRECACHE_DELAY_MS - 1);
    expect(idleCallbacks).toHaveLength(0);
    await vi.advanceTimersByTimeAsync(1);
    expect(idleCallbacks).toHaveLength(1);
    expect(worker.postMessage).not.toHaveBeenCalled();

    idleCallbacks[0]();
    await vi.waitFor(() => expect(worker.postMessage).toHaveBeenCalledWith({ type: 'precache' }));
  });

  it('is asked anyway where the browser has no idle callback', async () => {
    const { worker } = phone({ idle: false });
    pageState('complete'); // already loaded when the app started
    registerServiceWorker(true);
    await vi.advanceTimersByTimeAsync(PRECACHE_DELAY_MS);
    expect(worker.postMessage).toHaveBeenCalledWith({ type: 'precache' });
  });

  it.each([
    ['data saver', { saveData: true, effectiveType: '4g' }],
    ['2G', { saveData: false, effectiveType: '2g' }],
    ['slow 2G', { saveData: false, effectiveType: 'slow-2g' }],
  ])('is not asked for the other pages on %s', async (_name, connection) => {
    const { container, worker, idleCallbacks } = phone({ connection });
    registerServiceWorker(true);
    window.dispatchEvent(new Event('load'));
    await vi.advanceTimersByTimeAsync(PRECACHE_DELAY_MS);
    idleCallbacks.forEach((callback) => callback());
    await vi.advanceTimersByTimeAsync(0);
    // Still registered: pages already opened keep working offline.
    expect(container.register).toHaveBeenCalled();
    expect(worker.postMessage).not.toHaveBeenCalled();
  });

  it('is removed, not registered, by a development server', async () => {
    const old = { unregister: vi.fn() };
    const { container } = phone();
    container.getRegistrations.mockResolvedValue([old]);
    registerServiceWorker(false);
    window.dispatchEvent(new Event('load'));
    await vi.advanceTimersByTimeAsync(PRECACHE_DELAY_MS);
    expect(container.register).not.toHaveBeenCalled();
    expect(old.unregister).toHaveBeenCalled();
  });
});

describe('a connection worth saving data on', () => {
  it('is one with data saver on or a 2G speed', () => {
    expect(savesData({ saveData: true, effectiveType: '4g' })).toBe(true);
    expect(savesData({ effectiveType: '2g' })).toBe(true);
    expect(savesData({ effectiveType: 'slow-2g' })).toBe(true);
    expect(savesData({ effectiveType: '3g' })).toBe(false);
    expect(savesData({ effectiveType: '4g', saveData: false })).toBe(false);
    // A browser that cannot say is not held back.
    expect(savesData(undefined)).toBe(false);
  });
});
