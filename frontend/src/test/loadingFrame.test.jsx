import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { act } from '@testing-library/react';
import { createRoot } from 'react-dom/client';
import { describe, expect, it } from 'vitest';

import tailwind from '../../tailwind.config.js';

/**
 * index.html's loading frame: what a farmer sees while the app's code
 * downloads. It must look like the app's own top bar, so it is checked
 * against the theme and the bar's component, not just written once.
 */
const here = path.dirname(fileURLToPath(import.meta.url));
const HTML = fs.readFileSync(path.join(here, '../../index.html'), 'utf8');
const NAVBAR = fs.readFileSync(path.join(here, '../components/Navbar.jsx'), 'utf8');
const HOME = fs.readFileSync(path.join(here, '../pages/HomePage.jsx'), 'utf8');
const INDEX_CSS = fs.readFileSync(path.join(here, '../index.css'), 'utf8');
const { navy } = tailwind.theme.extend.colors;

const page = new DOMParser().parseFromString(HTML, 'text/html');
const frame = page.querySelector('#root > #boot');
const style = [...page.querySelectorAll('style')].map((element) => element.textContent).join('');
// Rules as written, so a test can read one property of one selector.
const rule = (selector, css = style) =>
  css.match(new RegExp(`${selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\{([^}]*)\\}`))?.[1] || '';
const darkCss = style.slice(style.indexOf('@media (prefers-color-scheme:dark)'));

describe('the loading frame', () => {
  it('fills #root until the app renders', () => {
    expect(frame).not.toBeNull();
    expect(page.getElementById('root').children).toHaveLength(1);
    expect(frame.querySelector('header nav')).not.toBeNull();
    expect(frame.querySelectorAll('main i').length).toBeGreaterThanOrEqual(3);
  });

  it('says it is loading, in Hindi and English', () => {
    const status = frame.querySelector('[role="status"]');
    expect(status.textContent).toBe('लोड हो रहा है… · Loading…');
    expect(status.querySelector('[lang="en"]').textContent).toBe('Loading…');
  });

  it("is the phone's top bar: its name, colour and height", () => {
    // The bar the app draws (components/Navbar.jsx)...
    expect(NAVBAR).toContain('मंडी सहायक');
    expect(NAVBAR).toMatch(/bg-navy-700 .*dark:bg-navy-950/);
    expect(NAVBAR).toContain('h-14');
    // ...is the bar the frame draws.
    expect(frame.querySelector('header b').textContent).toBe('मंडी सहायक');
    expect(rule('#boot header')).toContain(`background:${navy[700]}`);
    expect(rule('#boot nav')).toContain('height:56px');
    expect(rule('#boot header', darkCss)).toContain(`background:${navy[950]}`);
  });

  it("keeps the app's side space from 640 px, so the name does not move when the app takes over", () => {
    // The app's bar and home page sit in .container-page: 16 px at the sides,
    // 24 px from Tailwind's sm breakpoint (640 px; the theme keeps the default).
    expect(INDEX_CSS).toMatch(/\.container-page \{\s*@apply [^;]*\bpx-4 sm:px-6;/);
    expect(NAVBAR).toContain('className="container-page');
    expect(HOME).toContain('container-page py-4 sm:py-6');
    expect(tailwind.theme.screens).toBeUndefined();

    const tabletAt = style.indexOf('@media (min-width:640px)');
    const wideAt = style.indexOf('@media (min-width:1024px)');
    expect(tabletAt).toBeGreaterThan(-1);
    // Before the wide-screen rules, so the rail's own padding still wins there.
    expect(tabletAt).toBeLessThan(wideAt);
    const tablet = style.slice(tabletAt, wideAt);
    expect(rule('#boot nav')).toContain('padding:0 16px');
    expect(rule('#boot nav', tablet)).toContain('padding:0 24px');
    expect(rule('#boot main', tablet)).toContain('padding:24px');
  });

  it('follows a dark phone into dark mode', () => {
    expect(style).toContain('@media (prefers-color-scheme:dark)');
    expect(rule('#boot', darkCss)).toContain('background:#0e151f');
    expect(rule('#boot i', darkCss)).toContain('background:#1b2533');
  });

  it('needs no script: the page allows none inline', () => {
    for (const script of page.querySelectorAll('script')) {
      expect(script.getAttribute('src')).toBeTruthy();
      expect(script.textContent.trim()).toBe('');
    }
    expect(page.querySelectorAll('[onload], [onclick], [onerror]')).toHaveLength(0);
  });

  it('stays small: about 2 KB with its styles', () => {
    const bytes = (text) => new TextEncoder().encode(text).length;
    const markup = HTML.slice(HTML.indexOf('<div id="root">'), HTML.indexOf('<script type="module"'));
    expect(bytes(style) + bytes(markup)).toBeLessThan(2400);
  });

  it("is replaced by React's first render", async () => {
    const root = document.createElement('div');
    root.innerHTML = page.getElementById('root').innerHTML;
    expect(root.querySelector('#boot')).not.toBeNull();
    await act(async () => createRoot(root).render(<p>the app</p>));
    expect(root.querySelector('#boot')).toBeNull();
    expect(root.textContent).toBe('the app');
  });
});
