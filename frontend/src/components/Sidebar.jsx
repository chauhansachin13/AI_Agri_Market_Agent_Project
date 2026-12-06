import { NavLink, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.jsx';
import { LINKS } from '../data/nav.js';
import useTheme from '../hooks/useTheme.js';
import Icon from './Icon.jsx';

/**
 * Navigation on a wide screen, in the same navy as the phone's bottom bar.
 * On a laptop (1024–1279px) it is a narrow rail — an icon over a short name —
 * so the page keeps its width; from 1280px it opens into a drawer with the
 * full names. Light/dark and the account sit at the foot; the answer language
 * is in the bar at the top, beside the box questions are asked in.
 */
const ROW =
  'ripple flex w-full items-center justify-center gap-3 rounded-xl px-2 py-2 text-sm transition-colors xl:justify-start xl:px-3';

function Item({ link }) {
  const name = `${link.label} · ${link.hi}`;
  return (
    <NavLink
      to={link.to}
      end={link.end}
      aria-label={name}
      title={name}
      className={({ isActive }) =>
        `ripple flex flex-col items-center gap-1 rounded-xl px-1 py-2 text-center transition-colors xl:flex-row xl:gap-3 xl:px-3 xl:py-2.5 xl:text-left ${
          isActive ? 'bg-white text-navy-800' : 'text-white/85 hover:bg-white/10 hover:text-white'
        }`
      }
    >
      {({ isActive }) => (
        <>
          <Icon name={link.icon} className="h-5 w-5 shrink-0" />
          {/* Under the icon on the rail, beside it in the drawer. */}
          <span className="min-w-0 leading-tight">
            <span className="block text-[11px] font-semibold xl:text-sm">
              <span className="xl:hidden">{link.short || link.label}</span>
              <span className="hidden xl:inline">{link.label}</span>
            </span>
            <span
              lang="hi"
              className={`block text-[10px] xl:truncate xl:text-xs ${
                isActive ? 'text-navy-600' : 'text-white/60'
              }`}
            >
              <span className="xl:hidden">{link.shortHi || link.hi}</span>
              <span className="hidden xl:inline">{link.hi}</span>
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
  const themeLabel = theme === 'dark' ? 'Light mode · हल्का' : 'Dark mode · गहरा';

  return (
    <aside
      aria-label="Main · मुख्य"
      className="fixed inset-y-0 left-0 z-40 hidden w-20 flex-col bg-navy-800 text-white dark:border-r dark:border-white/10 dark:bg-navy-950 lg:flex xl:w-60"
    >
      <NavLink
        to="/"
        title="मंडी सहायक · Agri Market AI"
        className="flex h-16 shrink-0 items-center justify-center gap-2.5 px-2 font-semibold xl:justify-start xl:px-5"
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/15">
          <Icon name="sprout" className="h-5 w-5" />
        </span>
        <span className="hidden leading-tight xl:block">
          <span className="block text-[1.05rem]" lang="hi">
            मंडी सहायक
          </span>
          <span className="block text-xs font-normal text-white/60">Agri Market AI</span>
        </span>
      </NavLink>

      <nav className="flex-1 overflow-y-auto px-2 py-2 xl:px-3" aria-label="Pages · पन्ने">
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

      <div className="space-y-1 border-t border-white/10 p-2 xl:p-3">
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={themeLabel}
          title={themeLabel}
          className={`${ROW} text-white/85 hover:bg-white/10 hover:text-white`}
        >
          <span key={theme} className="animate-spin-in">
            <Icon name={theme === 'dark' ? 'sun' : 'moon'} className="h-5 w-5" />
          </span>
          <span className="hidden xl:inline">{themeLabel}</span>
        </button>

        {isAuthenticated ? (
          <div className="flex flex-col gap-1 xl:flex-row xl:items-center">
            <NavLink
              to="/profile"
              aria-label={`${user?.name || ''} · Profile · प्रोफ़ाइल`}
              title="Your profile · आपकी जानकारी"
              className={`${ROW} min-w-0 flex-1 hover:bg-white/10`}
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-sm font-bold text-navy-800">
                {user?.name?.slice(0, 1) || '?'}
              </span>
              <span className="hidden min-w-0 leading-tight xl:block">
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
              aria-label="Sign out · लॉग आउट"
              title="Sign out · लॉग आउट"
              className="ripple mx-auto flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white/80 hover:bg-white/10 hover:text-white"
            >
              <Icon name="logout" />
            </button>
          </div>
        ) : (
          <NavLink
            to="/login"
            aria-label="Sign in · लॉगिन"
            title="Sign in · लॉगिन"
            className="ripple flex min-h-[2.5rem] w-full items-center justify-center gap-2 rounded-xl bg-white text-sm font-semibold text-navy-800 hover:bg-navy-50"
          >
            <Icon name="user" className="h-5 w-5 xl:hidden" />
            <span className="hidden xl:inline">Sign in · लॉगिन</span>
          </NavLink>
        )}
      </div>
    </aside>
  );
}
