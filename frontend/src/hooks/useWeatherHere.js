import { useEffect, useState } from 'react';

import * as api from '../services/api.js';

// One decimal place is about 11 km: close enough for a forecast, and no finer
// position ever leaves the browser.
const coarse = (value) => Math.round(value * 10) / 10;

// Where location is already allowed, the browser usually has the position at
// once. The home place's weather waits this long for it, so it is not fetched
// and shown only to be replaced a moment later.
export const POSITION_WAIT_MS = 1000;

// A date as the forecast writes its days: YYYY-MM-DD, in local time.
const localDay = (date) =>
  [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0'))
    .join('-');

/**
 * The forecast as the card may show it. The worker's copy from an earlier
 * visit is never called live, and its days already past are dropped, because
 * the card calls the first day today. A copy with no day left is no forecast.
 */
function current(outlook) {
  if (!outlook?.fromCache) return outlook;
  const today = localDay(new Date());
  const days = (outlook.days || []).filter((day) => day.day >= today);
  if (!days.length) throw new Error('Only an old copy of the forecast');
  return { ...outlook, live: false, days };
}

/**
 * The week's weather where the farmer is now, else where they farm.
 *
 * The browser is asked for its position as the home screen opens. The home
 * place's weather is fetched at the same time, so the card never waits on the
 * permission prompt; if a position arrives, the weather there replaces it.
 * Where location is already allowed, the home place's weather is fetched only
 * if no position comes within POSITION_WAIT_MS or the weather there cannot be
 * fetched. `here` says which one is on screen.
 */
export default function useWeatherHere(place) {
  const [weather, setWeather] = useState(null);
  const [status, setStatus] = useState('loading');
  const [here, setHere] = useState(false);
  const { state, district } = place;

  useEffect(() => {
    let active = true;
    // Once the position's weather is on screen, the home place's must not
    // replace it, however late it arrives.
    let showingHere = false;
    // While the position's weather is on its way, a failed home request is
    // not yet a failure to show.
    let fetchingHere = false;
    let homeAsked = false;
    let homeFailed = false;
    let timer;
    setStatus('loading');
    setHere(false);

    const show = (outlook, atPosition) => {
      setWeather(outlook);
      setHere(atPosition);
      setStatus('ready');
    };

    const fetchHome = () => {
      if (!active || homeAsked) return;
      homeAsked = true;
      clearTimeout(timer);
      api
        .weatherOutlook({ state, district: district || undefined, days: 7 })
        .then(current)
        .then((outlook) => {
          if (active && !showingHere) show(outlook, false);
        })
        .catch(() => {
          homeFailed = true;
          if (active && !showingHere && !fetchingHere) setStatus('failed');
        });
    };

    const fetchHere = (position) => {
      if (!active) return;
      fetchingHere = true;
      // The home place's weather is needed now only if this one fails.
      clearTimeout(timer);
      api
        .weatherOutlook({
          lat: coarse(position.coords.latitude),
          lon: coarse(position.coords.longitude),
          days: 7,
        })
        .then(current)
        .then((outlook) => {
          if (!active) return;
          showingHere = true;
          show(outlook, true);
        })
        .catch(() => {
          fetchingHere = false;
          if (!active) return;
          // The home place's weather stays, is on its way, or is fetched now.
          if (!homeAsked) fetchHome();
          else if (homeFailed) setStatus('failed');
        });
    };

    const geolocation = typeof navigator === 'undefined' ? null : navigator.geolocation;
    const permissions = geolocation ? navigator.permissions : null;
    // A prompt may never be answered, so only an allowed location is waited for.
    if (permissions?.query) {
      timer = setTimeout(fetchHome, POSITION_WAIT_MS);
      Promise.resolve()
        .then(() => permissions.query({ name: 'geolocation' }))
        .then((permission) => {
          if (permission?.state !== 'granted') fetchHome();
        })
        .catch(fetchHome);
    } else {
      fetchHome();
    }
    geolocation?.getCurrentPosition(fetchHere, fetchHome, {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 30 * 60 * 1000,
    });

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [state, district]);

  return { weather, status, here };
}
