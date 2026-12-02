import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import AnimatedNumber from '../components/AnimatedNumber.jsx';
import Sheet from '../components/Sheet.jsx';
import { SnackbarProvider, useSnackbar } from '../context/SnackbarContext.jsx';
import { installRipple } from '../motion/ripple.js';
import { stagger } from '../motion/stagger.js';

// Motion must never change what ends up on screen: each test checks the
// final state, and that it arrives even when animation frames never run.

describe('stagger', () => {
  it('spaces a list out and caps the wait for a long one', () => {
    expect(stagger(0)).toEqual({ animationDelay: '0ms' });
    expect(stagger(2, 50)).toEqual({ animationDelay: '100ms' });
    expect(stagger(40, 45, 8)).toEqual({ animationDelay: '360ms' });
  });
});

describe('AnimatedNumber', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('shows its first value as it is', () => {
    render(<AnimatedNumber value={1210} format={(v) => `₹${v}`} />);
    expect(screen.getByText('₹1210')).toBeInTheDocument();
  });

  it('always settles on the exact new value', () => {
    const { rerender } = render(<AnimatedNumber value={1210} format={(v) => `₹${v}`} />);
    rerender(<AnimatedNumber value={1452} format={(v) => `₹${v}`} />);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(screen.getByText('₹1452')).toBeInTheDocument();
  });

  it('counts up to its value when asked to', () => {
    render(<AnimatedNumber value={30} fromOnMount={22} duration={400} />);
    act(() => {
      vi.advanceTimersByTime(700);
    });
    expect(screen.getByText('30')).toBeInTheDocument();
  });
});

describe('Sheet', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('plays its exit before it closes', () => {
    const onClose = vi.fn();
    render(
      <Sheet title="Wheat" onClose={onClose}>
        <p>details</p>
      </Sheet>,
    );
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.getByRole('dialog')).toHaveAttribute('data-closing');
    expect(onClose).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('closes when pulled down by its handle, and springs back from a small pull', () => {
    // A real finger takes time: the small pull below is slow, not a flick.
    let now = 0;
    vi.spyOn(performance, 'now').mockImplementation(() => now);
    const onClose = vi.fn();
    render(
      <Sheet title="Wheat" onClose={onClose}>
        <p>details</p>
      </Sheet>,
    );
    const handle = screen.getByText('Wheat');
    fireEvent.pointerDown(handle, { clientY: 100, button: 0 });
    fireEvent.pointerMove(handle, { clientY: 130 });
    now = 500;
    fireEvent.pointerUp(handle, { clientY: 130 });
    expect(screen.getByRole('dialog').style.transform).toBe('');
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.pointerDown(handle, { clientY: 100, button: 0 });
    fireEvent.pointerMove(handle, { clientY: 260 });
    now = 1200;
    fireEvent.pointerUp(handle, { clientY: 260 });
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(onClose).toHaveBeenCalledTimes(1);
    vi.restoreAllMocks();
  });
});

function Confirm() {
  const { show } = useSnackbar();
  return (
    <button type="button" onClick={() => show('Alert added')}>
      add
    </button>
  );
}

describe('snackbar', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('confirms an action and then goes away on its own', () => {
    render(
      <SnackbarProvider>
        <Confirm />
      </SnackbarProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'add' }));
    expect(screen.getByRole('status')).toHaveTextContent('Alert added');
    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(screen.getByRole('status')).not.toHaveTextContent('Alert added');
  });

  it('is a harmless no-op outside a provider', () => {
    render(<Confirm />);
    expect(() => fireEvent.click(screen.getByRole('button', { name: 'add' }))).not.toThrow();
  });
});

describe('ripple', () => {
  let uninstall;
  afterEach(() => uninstall?.());

  it('grows from a pressed button and removes itself', () => {
    vi.useFakeTimers();
    uninstall = installRipple(document);
    render(
      <button type="button" className="btn">
        Sell
      </button>,
    );
    const button = screen.getByRole('button', { name: 'Sell' });
    fireEvent.pointerDown(button, { button: 0, clientX: 10, clientY: 10 });
    expect(button.querySelector('.ripple-ink')).not.toBeNull();
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(button.querySelector('.ripple-ink')).toBeNull();
    vi.useRealTimers();
  });

  it('stays still for a reader who asked for less motion', () => {
    const original = window.matchMedia;
    window.matchMedia = (query) => ({ matches: query.includes('reduce'), addEventListener() {}, removeEventListener() {} });
    uninstall = installRipple(document);
    render(
      <button type="button" className="btn">
        Wait
      </button>,
    );
    const button = screen.getByRole('button', { name: 'Wait' });
    fireEvent.pointerDown(button, { button: 0 });
    expect(button.querySelector('.ripple-ink')).toBeNull();
    window.matchMedia = original;
  });
});
