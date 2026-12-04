import { NavLink, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { LINKS } from '../data/nav.js';
import useTheme from '../hooks/useTheme.js';
import Icon from './Icon.jsx';
import LanguageSwitcher from './LanguageSwitcher.jsx';

/**
 * Navigation on a wide screen: every page one click away, always in view, in
 * the same navy as the phone's bottom bar. Settings and the account sit at the
 * foot of the bar, so the top of each page is left for the page itself.
 */
function Item({ link }) {
  return (
    <NavLink
      to={link.to}
      end={link.end}
      className={({ isActive }) =>
        `ripple flex items-center gap-3 rounded-xl px-3 py-2.5 transition-colors ${
          isActive ? 'bg-white text-navy-800' : 'text-white/85 hover:bg-white/10 hover:text-white'
        }`
      }
    >
      {({ isActive }) => (
        <>
          <Icon name={link.icon} className="h-5 w-5 shrink-0" />
          <span className="min-w-0 leading-tight">
            <span className="block text-sm font-semibold">{link.label}</span>
            <span
              lang="hi"
              className={`block truncate text-xs ${isActive ? 'text-navy-600' : 'text-white/60'}`}
            >
              {link.hi}
            </span>
          </span>
        </>
      )}
    </NavLink>
  );
}

export default function Sidebar() {
  const { isAuthenticated, user, signOut } = useAuth();
  const [theme, toggleTheme] = useTheme();
  const navigate = useNavigate();
  const primary = LINKS.filter((link) => !link.secondary);
  const secondary = LINKS.filter((link) => link.secondary);

  return (
    <aside
      aria-label="Main · मुख्य"
      className="fixed inset-y-0 left-0 z-40 hidden w-60 flex-col bg-navy-800 text-white dark:border-r dark:border-white/10 dark:bg-navy-950 lg:flex"
    >
      <NavLink to="/" className="flex h-16 shrink-0 items-center gap-2.5 px-5 font-semibold">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/15">
          <Icon name="sprout" className="h-5 w-5" />
        </span>
        <span className="leading-tight">
          <span className="block text-[1.05rem]" lang="hi">
            मंडी सहायक
          </span>
          <span className="block text-xs font-normal text-white/60">Agri Market AI</span>
        </span>
      </NavLink>

      <nav className="flex-1 overflow-y-auto px-3 py-2" aria-label="Pages · पन्ने">
        <ul className="space-y-1">
          {primary.map((link) => (
            <li key={link.to}>
              <Item link={link} />
            </li>
          ))}
        </ul>
        <ul className="mt-3 space-y-1 border-t border-white/10 pt-3">
          {secondary.map((link) => (
            <li key={link.to}>
              <Item link={link} />
            </li>
          ))}
        </ul>
      </nav>

      <div className="space-y-2 border-t border-white/10 p-3">
        <div>
          <p className="mb-1 px-1 text-xs text-white/60">Answer language · जवाब की भाषा</p>
          <LanguageSwitcher compact tone="dark" fullWidth />
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          className="ripple flex w-full items-center gap-3 rounded-xl px-3 py-2 text-sm text-white/85 transition-colors hover:bg-white/10 hover:text-white"
        >
          <span key={theme} className="animate-spin-in">
            <Icon name={theme === 'dark' ? 'sun' : 'moon'} className="h-5 w-5" />
          </span>
          {theme === 'dark' ? 'Light mode · हल्का' : 'Dark mode · गहरा'}
        </button>

        {isAuthenticated ? (
          <div className="flex items-center gap-1">
            <NavLink
              to="/profile"
              className="ripple flex min-w-0 flex-1 items-center gap-3 rounded-xl px-3 py-2 hover:bg-white/10"
              title="Your profile · आपकी जानकारी"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-sm font-bold text-navy-800">
                {user?.name?.slice(0, 1) || '?'}
              </span>
              <span className="min-w-0 leading-tight">
                <span className="block truncate text-sm font-semibold">{user?.name}</span>
                <span className="block text-xs text-white/60">Profile · प्रोफ़ाइल</span>
              </span>
            </NavLink>
            <button
              type="button"
              onClick={() => {
                signOut();
                navigate('/');
              }}
              aria-label="Sign out"
              title="Sign out · लॉग आउट"
              className="ripple flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white/80 hover:bg-white/10 hover:text-white"
            >
              <Icon name="logout" />
            </button>
          </div>
        ) : (
          <NavLink
            to="/login"
            className="ripple flex min-h-[2.5rem] w-full items-center justify-center rounded-xl bg-white text-sm font-semibold text-navy-800 hover:bg-navy-50"
          >
            Sign in · लॉगिन
          </NavLink>
        )}
      </div>
    </aside>
  );
}
