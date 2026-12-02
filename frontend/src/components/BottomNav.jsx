import { NavLink } from 'react-router-dom';

import Icon from './Icon.jsx';

/**
 * On a phone, the five things a farmer does, under the thumb: a floating bar
 * with a white pill behind the page you are on. Less-used pages stay in the
 * menu at the top.
 */
const TABS = [
  { to: '/', icon: 'home', hi: 'होम', en: 'Home', end: true },
  { to: '/chat', icon: 'chat', hi: 'पूछें', en: 'Ask' },
  { to: '/dashboard', icon: 'prices', hi: 'भाव', en: 'Prices' },
  { to: '/market', icon: 'store', hi: 'बाज़ार', en: 'Market' },
  { to: '/alerts', icon: 'bell', hi: 'अलर्ट', en: 'Alerts' },
];

export default function BottomNav() {
  return (
    <nav
      aria-label="Main · मुख्य"
      className="fixed inset-x-3 bottom-[calc(0.75rem+env(safe-area-inset-bottom))] z-40 rounded-2xl bg-navy-800 px-1 shadow-lift dark:bg-navy-900 dark:ring-1 dark:ring-white/10 lg:hidden"
    >
      <ul className="mx-auto grid max-w-md grid-cols-5">
        {TABS.map((tab) => (
          <li key={tab.to}>
            <NavLink
              to={tab.to}
              end={tab.end}
              aria-label={`${tab.en} · ${tab.hi}`}
              className="ripple flex min-h-[3.75rem] flex-col items-center justify-center gap-1 rounded-xl text-[0.7rem] text-white"
            >
              {({ isActive }) => (
                <>
                  <span
                    aria-hidden="true"
                    className={`flex h-7 w-12 items-center justify-center rounded-full transition-colors duration-200 ${
                      // The pill grows out from the icon when its tab is chosen.
                      isActive ? 'animate-pill-in bg-white text-navy-800' : 'text-white/70'
                    }`}
                  >
                    <Icon name={tab.icon} className="h-5 w-5" />
                  </span>
                  <span
                    lang="hi"
                    aria-hidden="true"
                    className={`leading-none ${isActive ? 'font-semibold text-white' : 'text-white/70'}`}
                  >
                    {tab.hi}
                  </span>
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}
