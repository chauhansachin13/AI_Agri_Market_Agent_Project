import '@testing-library/jest-dom/vitest';

// Recharts sizes itself from ResizeObserver, which jsdom does not implement.
// A no-op stub is not enough — the observer must actually report a non-zero
// box, or ResponsiveContainer refuses to draw and logs a warning.
globalThis.ResizeObserver = class {
  constructor(callback) {
    this.callback = callback;
  }

  observe(target) {
    const contentRect = { width: 1024, height: 768, top: 0, left: 0, bottom: 768, right: 1024 };
    this.callback([{ target, contentRect, contentBoxSize: [{ inlineSize: 1024, blockSize: 768 }] }], this);
  }

  unobserve() {}
  disconnect() {}
};

// The service worker and build tests run in Node, with no DOM to set up.
const hasDom = typeof globalThis.HTMLElement !== 'undefined';

// jsdom performs no layout, so every element reports a zero-sized box and
// ResponsiveContainer refuses to draw. Reporting a fixed viewport lets the
// chart render its SVG in tests instead of bailing out with a warning.
if (hasDom) {
  for (const [property, value] of [
    ['offsetWidth', 1024],
    ['offsetHeight', 768],
    ['clientWidth', 1024],
    ['clientHeight', 768],
  ]) {
    Object.defineProperty(globalThis.HTMLElement.prototype, property, {
      configurable: true,
      value,
    });
  }
}

if (typeof globalThis.matchMedia === 'undefined') {
  globalThis.matchMedia = () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
  });
}

// jsdom has no PointerEvent, so pointer events reach handlers without their
// coordinates or button. A MouseEvent carries both; this is enough for the
// sheet's drag and the tap ripple to be tested.
if (hasDom && typeof globalThis.PointerEvent === 'undefined') {
  globalThis.PointerEvent = class PointerEvent extends MouseEvent {
    constructor(type, params = {}) {
      super(type, params);
      this.pointerId = params.pointerId ?? 1;
      this.pointerType = params.pointerType ?? 'mouse';
    }
  };
}
