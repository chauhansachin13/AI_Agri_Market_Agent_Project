import { NavLink } from 'react-router-dom';

/**
 * On a phone, the five things a farmer does, under the thumb: big icons with
 * a Hindi label, always one tap away. Less-used pages stay in the ☰ menu.
 */
const TABS = [
  { to: '/', icon: '🏠', hi: 'होम', en: 'Home', end: true },
  { to: '/chat', icon: '💬', hi: 'पूछें', en: 'Ask' },
  { to: '/dashboard', icon: '📊', hi: 'भाव', en: 'Prices' },
  { to: '/market', icon: '🛒', hi: 'बाज़ार', en: 'Market' },
  { to: '/alerts', icon: '🔔', hi: 'अलर्ट', en: 'Alerts' },
];

export default function BottomNav() {
  return (
    <nav
      aria-label="Main · मुख्य"
      className="fixed inset-x-0 bottom-0 z-40 border-t bg-[rgb(var(--surface))]/95 pb-[env(safe-area-inset-bottom)] shadow-[0_-8px_24px_-12px_rgb(16_24_20_/_0.18)] backdrop-blur lg:hidden"
    >
      <ul className="mx-auto grid max-w-md grid-cols-5">
        {TABS.map((tab) => (
          <li key={tab.to}>
            <NavLink
              to={tab.to}
              end={tab.end}
              aria-label={`${tab.en} · ${tab.hi}`}
              className={({ isActive }) =>
                `group flex min-h-[3.75rem] flex-col items-center justify-center gap-0.5 text-[0.7rem] font-medium transition-colors ${
                  isActive ? 'text-mandi-700 dark:text-mandi-300' : 'muted'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    aria-hidden="true"
                    className={`flex h-8 w-12 items-center justify-center rounded-full text-xl transition-all duration-300 ease-smooth ${
                      isActive ? 'scale-110 bg-mandi-500/15' : 'group-active:scale-90'
                    }`}
                  >
                    {tab.icon}
                  </span>
                  <span lang="hi" aria-hidden="true" className="leading-none">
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
