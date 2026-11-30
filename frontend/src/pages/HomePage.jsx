import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

import AskBox from '../components/AskBox.jsx';
import FarmingAdvice from '../components/home/FarmingAdvice.jsx';
import TodayPrices from '../components/home/TodayPrices.jsx';
import WeatherHero from '../components/home/WeatherHero.jsx';
import Icon from '../components/Icon.jsx';
import useHomePlace from '../hooks/useHomePlace.js';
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
        <div className="[grid-area:weather]">
          <WeatherHero weather={weather} place={place} status={status} />
        </div>

        <section className="surface p-4 [grid-area:ask]" aria-labelledby="ask-title">
          <h2 id="ask-title" className="text-base" lang="hi">कुछ भी पूछें</h2>
          <p className="muted text-xs">
            भाव, MSP, कब बेचें, कैसे रखें — लिखकर या बोलकर, अपनी भाषा में।
          </p>
          <AskBox />
        </section>

        <div className="[grid-area:prices]">
          <TodayPrices state={place.state} />
        </div>

        <div className="[grid-area:advice]">
          <FarmingAdvice weather={weather} />
        </div>

        <nav aria-label="More · और" className="grid grid-cols-4 gap-2 [grid-area:links]">
          {SHORTCUTS.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              className="surface flex flex-col items-center gap-1.5 px-1 py-3 text-center transition-colors hover:border-navy-300 active:bg-soil-50"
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
