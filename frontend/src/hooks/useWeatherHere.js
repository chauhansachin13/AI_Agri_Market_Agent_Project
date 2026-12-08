import { useEffect, useState } from 'react';

import * as api from '../services/api.js';

// How long the home screen waits for the browser's position before showing
// the home place's weather. A position that arrives later still replaces it.
export const POSITION_GRACE_MS = 1500;

// One decimal place is about 11 km: close enough for a forecast, and no finer
// position ever leaves the browser.
const coarse = (value) => Math.round(value * 10) / 10;

/**
 * The week's weather where the farmer is now, else where they farm.
 *
 * The browser is asked for its position when the home screen opens. While it
 * has not answered, and if it refuses or cannot tell, the home place's
 * weather is shown, so the card never waits on the permission prompt.
 * `here` says which one is on screen.
 */
export default function useWeatherHere(place) {
  const [weather, setWeather] = useState(null);
  const [status, setStatus] = useState('loading');
  const [here, setHere] = useState(false);
  const { state, district } = place;

  useEffect(() => {
    let active = true;
    let usingPosition = false;
    let homeOutlook = null;
    setStatus('loading');
    setHere(false);

    const showHome = () => {
      homeOutlook ??= api.weatherOutlook({ state, district: district || undefined, days: 7 });
      homeOutlook
        .then((outlook) => {
          if (!active || usingPosition) return;
          setWeather(outlook);
          setHere(false);
          setStatus('ready');
        })
        .catch(() => {
          if (active && !usingPosition) setStatus('failed');
        });
    };

    const timer = setTimeout(showHome, POSITION_GRACE_MS);
    const noPosition = () => {
      if (!active) return;
      usingPosition = false;
      clearTimeout(timer);
      showHome();
    };

    const geolocation = typeof navigator === 'undefined' ? null : navigator.geolocation;
    if (!geolocation) {
      noPosition();
    } else {
      geolocation.getCurrentPosition(
        (position) => {
          if (!active) return;
          usingPosition = true;
          clearTimeout(timer);
          api
            .weatherOutlook({
              lat: coarse(position.coords.latitude),
              lon: coarse(position.coords.longitude),
              days: 7,
            })
            .then((outlook) => {
              if (!active) return;
              setWeather(outlook);
              setHere(true);
              setStatus('ready');
            })
            .catch(noPosition);
        },
        noPosition,
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 30 * 60 * 1000 },
      );
    }

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [state, district]);

  return { weather, status, here };
}
