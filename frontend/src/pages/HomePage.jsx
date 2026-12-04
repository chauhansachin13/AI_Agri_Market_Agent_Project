import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

import AskBox from '../components/AskBox.jsx';
import FarmingAdvice from '../components/home/FarmingAdvice.jsx';
import TodayPrices from '../components/home/TodayPrices.jsx';
import WeatherHero from '../components/home/WeatherHero.jsx';
import Icon from '../components/Icon.jsx';
import useHomePlace from '../hooks/useHomePlace.js';
import { stagger } from '../motion/stagger.js';
import * as api from '../services/api.js';

/**
 * The app's home: what a farmer opens it for, in the order they need it.
 * Today's weather where they farm, a box to ask anything, today's prices,
 * what the weather means for the work in hand, and the rest of the app.
 */
const SHORTCUTS = [
  { to: '/prices', icon: 'trend', hi: 'भाव का रुझान', en: 'Trends' },
  { to: '/market', icon: 'store', hi: 'फसल बेचें', en: 'Market' },
  { to: '/alerts', icon: 'bell', hi: 'भाव अलर्ट', en: 'Alerts' },
  { to: '/accuracy', icon: 'target', hi: 'कितना सही?', en: 'Accuracy' },
];

function useWeather({ state, district }) {
  const [weather, setWeather] = useState(null);
  const [status, setStatus] = useState('loading');

  useEffect(() => {
    let active = true;
    setStatus('loading');
    api
      .weatherOutlook({ state, district: district || undefined, days: 7 })
      .then((outlook) => {
        if (!active) return;
        setWeather(outlook);
        setStatus('ready');
      })
      .catch(() => active && setStatus('failed'));
    return () => {
      active = false;
    };
  }, [state, district]);

  return { weather, status };
}

export default function HomePage() {
  const place = useHomePlace();
  const { weather, status } = useWeather(place);

  return (
    <div className="container-page py-4 sm:py-6">
      <h1 className="sr-only">मंडी सहायक · Agri Market AI</h1>

      <div className="home-grid">
        {/* The sections arrive in the order a farmer reads them. */}
        <div className="animate-rise-in [grid-area:weather]" style={stagger(0, 70)}>
          <WeatherHero weather={weather} place={place} status={status} />
        </div>

        <section
          className="surface animate-rise-in p-4 [grid-area:ask]"
          style={stagger(1, 70)}
          aria-labelledby="ask-title"
        >
          <h2 id="ask-title" className="text-base" lang="hi">कुछ भी पूछें</h2>
          <p className="muted text-xs">
            भाव, MSP, कब बेचें, कैसे रखें — लिखकर या बोलकर, अपनी भाषा में।
          </p>
          <AskBox />
        </section>

        <div className="animate-rise-in [grid-area:prices]" style={stagger(2, 70)}>
          <TodayPrices state={place.state} />
        </div>

        <div className="animate-rise-in [grid-area:advice]" style={stagger(3, 70)}>
          <FarmingAdvice weather={weather} />
        </div>

        {/* Shortcuts for a phone; on a wide screen the sidebar has them all. */}
        <nav aria-label="More · और" className="grid grid-cols-4 gap-2 [grid-area:links] lg:hidden">
          {SHORTCUTS.map((item, index) => (
            <Link
              key={item.to}
              to={item.to}
              style={stagger(index + 4, 70)}
              className="surface ripple animate-pop-in flex flex-col items-center gap-1.5 px-1 py-3 text-center text-navy-800 transition-[transform,border-color] duration-150 hover:border-navy-300 active:scale-95 dark:text-navy-100"
            >
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200">
                <Icon name={item.icon} />
              </span>
              <span className="text-xs font-medium leading-tight" lang="hi">{item.hi}</span>
            </Link>
          ))}
        </nav>
      </div>
    </div>
  );
}
