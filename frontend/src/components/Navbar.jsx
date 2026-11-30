import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';

import LanguageSwitcher from './LanguageSwitcher.jsx';
import { useAuth } from '../context/AuthContext.jsx';

const LINKS = [
  { to: '/', label: 'Home', hi: 'होम', end: true },
  { to: '/chat', label: 'Ask AI', hi: 'सवाल पूछें' },
  { to: '/dashboard', label: 'Mandi Board', hi: 'मंडी बोर्ड' },
  { to: '/prices', label: 'Trends', hi: 'रुझान' },
  { to: '/market', label: 'Marketplace', hi: 'बाज़ार' },
  { to: '/alerts', label: 'Alerts', hi: 'अलर्ट' },
  { to: '/accuracy', label: 'Accuracy', hi: 'सटीकता' },
];

const THEME_KEY = 'agri.theme';

function readTheme() {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    if (stored) return stored;
  } catch {
    /* storage unavailable */
  }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export default function Navbar() {
  const { isAuthenticated, user, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [theme, setTheme] = useState(readTheme);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* the choice simply will not survive a reload */
    }
  }, [theme]);

  // The header only earns its border and shadow once content is behind it.
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // Where the sliding pill sits: under whichever link is the current page.
  const linksRef = useRef(null);
  const [pill, setPill] = useState(null);
  useLayoutEffect(() => {
    const list = linksRef.current;
    if (!list) return undefined;
    const place = () => {
      const active = list.querySelector('a[aria-current="page"]');
      setPill(active ? { left: active.offsetLeft, width: active.offsetWidth } : null);
    };
    place();
    window.addEventListener('resize', place);
    document.fonts?.ready?.then(place);
    return () => window.removeEventListener('resize', place);
  }, [location.pathname]);

  // A route change should always close the mobile menu, however it happened.
  useEffect(() => setOpen(false), [location.pathname]);

  const handleSignOut = () => {
    signOut();
    navigate('/');
  };

  const linkClass = ({ isActive }) =>
    `relative isolate whitespace-nowrap rounded-lg px-3 py-2 text-sm transition-colors duration-200 ${
      isActive
        ? 'font-semibold text-mandi-800 dark:text-mandi-300'
        : 'muted hover:text-soil-900 dark:hover:text-soil-100'
    }`;

  return (
    <header
      className={`sticky top-0 z-50 transition-all duration-300 ${
        scrolled
          ? 'border-b bg-[rgb(var(--surface))]/80 shadow-card backdrop-blur-xl'
          : 'border-b border-transparent'
      }`}
    >
      <nav className="container-page flex h-16 items-center gap-2">
        <NavLink to="/" className="group flex shrink-0 items-center gap-2 font-bold tracking-tight">
          <span
            aria-hidden="true"
            className="inline-block text-xl transition-transform duration-300 group-hover:-rotate-12 group-hover:scale-125"
          >
            🌾
          </span>
          <span className="hidden sm:inline">Agri Market AI</span>
        </NavLink>

        <ul ref={linksRef} className="relative ml-6 hidden items-center gap-0.5 lg:flex">
          {/* One pill, shared by every link, that slides to the page you
              open. Plain CSS: framer-motion's layout engine would put ~44 kB
              on every first visit for this alone. */}
          {pill && (
            <li
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-0 rounded-lg bg-mandi-500/10 ring-1 ring-inset ring-mandi-500/25 transition-[left,width] duration-300 ease-smooth dark:bg-mandi-400/10"
              style={{ left: pill.left, width: pill.width }}
            />
          )}
          {LINKS.map((link) => (
            <li key={link.to}>
              <NavLink to={link.to} end={link.end} className={linkClass}>
                {link.label}
              </NavLink>
            </li>
          ))}
        </ul>

        <div className="ml-auto flex items-center gap-2">
          <div className="hidden sm:block">
            <LanguageSwitcher compact />
          </div>

          <button
            type="button"
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
            className="btn-ghost relative h-9 w-9 overflow-hidden p-0"
            aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            {/* The sun sets as the moon rises, and back. */}
            <span
              aria-hidden="true"
              className={`absolute transition-all duration-500 ease-smooth ${
                theme === 'dark' ? 'rotate-0 scale-100 opacity-100' : '-rotate-90 scale-0 opacity-0'
              }`}
            >
              ☀️
            </span>
            <span
              aria-hidden="true"
              className={`absolute transition-all duration-500 ease-smooth ${
                theme === 'dark' ? 'rotate-90 scale-0 opacity-0' : 'rotate-0 scale-100 opacity-100'
              }`}
            >
              🌙
            </span>
          </button>

          {isAuthenticated ? (
            <>
              <NavLink
                to="/profile"
                className="hidden max-w-[10rem] truncate text-sm hover:underline xl:block"
                title={user.name}
              >
                {user.name}
              </NavLink>
              <button
                type="button"
                onClick={handleSignOut}
                className="btn-ghost hidden whitespace-nowrap sm:inline-flex"
              >
                Sign out
              </button>
            </>
          ) : (
            <NavLink to="/login" className="btn-primary hidden whitespace-nowrap sm:inline-flex">
              Sign in
            </NavLink>
          )}

          <button
            type="button"
            className="btn-ghost h-9 w-9 p-0 lg:hidden"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label="Toggle navigation"
          >
            <span aria-hidden="true">{open ? '✕' : '☰'}</span>
          </button>
        </div>
      </nav>

      {/* How far down the page you are: a thin furrow that fills as you read. */}
      <div
        aria-hidden="true"
        className="scroll-progress absolute inset-x-0 bottom-0 h-0.5 bg-gradient-to-r from-mandi-500 via-harvest-400 to-mandi-500"
      />

      {open && (
        <div
          id="mobile-nav"
          className="animate-page-in border-t bg-[rgb(var(--surface))] px-4 pb-4 pt-2 lg:hidden"
        >
          <ul className="space-y-0.5">
            {LINKS.map((link, index) => (
              <li key={link.to} className="animate-pop-in" style={{ animationDelay: `${index * 35}ms` }}>
                <NavLink
                  to={link.to}
                  end={link.end}
                  className={({ isActive }) =>
                    `block rounded-xl px-3 py-3 text-sm transition-colors ${
                      isActive
                        ? 'bg-mandi-50 font-semibold text-mandi-800 dark:bg-mandi-500/10 dark:text-mandi-300'
                        : 'hover:bg-soil-900/[0.04] dark:hover:bg-white/[0.06]'
                    }`
                  }
                >
                  {link.label} · <span lang="hi">{link.hi}</span>
                </NavLink>
              </li>
            ))}
          </ul>

          <div className="mt-3 border-t pt-3">
            <LanguageSwitcher />
          </div>

          <div className="mt-3">
            {isAuthenticated ? (
              <button type="button" onClick={handleSignOut} className="btn-ghost w-full">
                Sign out
              </button>
            ) : (
              <NavLink to="/login" className="btn-primary w-full">
                Sign in
              </NavLink>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
