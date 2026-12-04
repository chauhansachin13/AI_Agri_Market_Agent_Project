import { useEffect, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { LINKS, TITLES } from '../data/nav.js';
import useTheme from '../hooks/useTheme.js';
import Icon from './Icon.jsx';
import LanguageSwitcher from './LanguageSwitcher.jsx';

const iconButton =
  'ripple flex h-10 w-10 items-center justify-center rounded-full text-white transition-colors hover:bg-white/10 active:bg-white/20';

export default function Navbar() {
  const { isAuthenticated, user, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [theme, toggleTheme] = useTheme();
  // An inner page's bar says where you are, as an app's does.
  const title = location.pathname !== '/' ? TITLES[location.pathname]?.hi : undefined;

  // A route change should always close the menu, however it happened.
  useEffect(() => setOpen(false), [location.pathname]);

  const goBack = () => {
    // React Router numbers its history entries; at the first one, go home.
    if ((window.history.state?.idx ?? 0) > 0) navigate(-1);
    else navigate('/');
  };

  const handleSignOut = () => {
    signOut();
    navigate('/');
  };

  return (
    // The phone's app bar. A wide screen has the sidebar and its own header.
    <header className="sticky top-0 z-50 bg-navy-700 text-white shadow-sm dark:border-b dark:border-white/10 dark:bg-navy-950 lg:hidden">
      <nav className="container-page flex h-14 items-center gap-1">
        {title && (
          <button type="button" onClick={goBack} className={`${iconButton} -ml-2`} aria-label="Back · वापस">
            <Icon name="back" />
          </button>
        )}

        <NavLink
          to="/"
          className={`${title ? 'hidden' : 'flex'} shrink-0 items-center gap-2.5 font-semibold`}
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/15">
            <Icon name="sprout" className="h-5 w-5" />
          </span>
          <span className="text-[1.05rem]" lang="hi">
            मंडी सहायक
          </span>
        </NavLink>

        {title && (
          <span className="truncate text-lg font-semibold" lang="hi">
            {title}
          </span>
        )}


        <div className="ml-auto flex items-center gap-1">
          <div className="hidden sm:block">
            <LanguageSwitcher compact tone="dark" />
          </div>

          <button
            type="button"
            onClick={toggleTheme}
            className={iconButton}
            aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            <span key={theme} className="animate-spin-in">
              <Icon name={theme === 'dark' ? 'sun' : 'moon'} />
            </span>
          </button>

          {isAuthenticated ? (
            <>
              <NavLink to="/profile" className={iconButton} aria-label={`Profile · ${user.name}`} title={user.name}>
                <Icon name="user" />
              </NavLink>
            </>
          ) : (
            <NavLink
              to="/login"
              className="ml-1 hidden min-h-[2.25rem] items-center rounded-lg bg-white px-3 text-sm font-semibold text-navy-800 hover:bg-navy-50 sm:inline-flex"
            >
              Sign in
            </NavLink>
          )}

          <button
            type="button"
            className={iconButton}
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label="Toggle navigation"
          >
            <Icon name={open ? 'close' : 'menu'} />
          </button>
        </div>
      </nav>

      {open && (
        <div id="mobile-nav" className="animate-rise-in border-t border-white/10 bg-[rgb(var(--surface))] text-soil-900 shadow-lift dark:text-soil-100">
          <ul className="container-page py-2">
            {LINKS.map((link) => (
              <li key={link.to}>
                <NavLink
                  to={link.to}
                  end={link.end}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-xl px-3 py-3 text-sm ${
                      isActive
                        ? 'bg-navy-50 font-semibold text-navy-800 dark:bg-navy-500/15 dark:text-navy-100'
                        : 'hover:bg-soil-100 dark:hover:bg-white/[0.06]'
                    }`
                  }
                >
                  <Icon name={link.icon} className="h-5 w-5 text-navy-600 dark:text-navy-200" />
                  <span lang="hi">{link.hi}</span>
                  <span className="muted text-xs">{link.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
          <div className="container-page space-y-3 border-t py-3">
            <LanguageSwitcher />
            {isAuthenticated ? (
              <button type="button" onClick={handleSignOut} className="btn-ghost w-full">
                <Icon name="logout" className="h-4 w-4" /> Sign out
              </button>
            ) : (
              <NavLink to="/login" className="btn-primary w-full">
                Sign in · लॉगिन
              </NavLink>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
