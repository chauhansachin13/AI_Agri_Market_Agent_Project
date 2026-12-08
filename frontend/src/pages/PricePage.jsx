import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import AnimatedNumber from '../components/AnimatedNumber.jsx';
import AskChips from '../components/AskChips.jsx';
import ConfidenceBar from '../components/ConfidenceBar.jsx';
import ErrorNote from '../components/ErrorNote.jsx';
import ForecastChart from '../components/ForecastChart.jsx';
import Icon from '../components/Icon.jsx';
import { TREND_MARK } from '../components/MandiCard.jsx';
import PageHeader from '../components/PageHeader.jsx';
import ShareButton from '../components/ShareButton.jsx';
import { CropSelect, DistrictSelect, StateSelect } from '../components/Pickers.jsx';
import TrendChart from '../components/TrendChart.jsx';
import WeatherCard from '../components/WeatherCard.jsx';
import useCatalog from '../hooks/useCatalog.js';
import useHomePlace from '../hooks/useHomePlace.js';
import * as api from '../services/api.js';
import { trendText } from '../services/share.js';

const WINDOWS = [
  { days: 30, en: '1 month', hi: '1 महीना' },
  { days: 45, en: '6 weeks', hi: '6 हफ़्ते' },
  { days: 90, en: '3 months', hi: '3 महीने' },
];

const rupees = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

const shortDate = (iso) => {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
};

/**
 * The page's answer in one card, before any chart: today's price, which way
 * it is moving, where it may be in a week, and how sure that is.
 */
export function PriceSummary({ name, hi, place, series, trend, forecast }) {
  const latest = series[series.length - 1];
  if (!latest) return null;

  const mark = TREND_MARK[trend?.direction] || null;
  const ahead = forecast?.points?.length ? forecast.points[forecast.points.length - 1] : null;
  const change = forecast?.expected_change_pct ?? 0;
  const flat = Math.abs(change) < 0.5;
  const rising = change > 0;
  const days = ahead?.horizon ?? forecast?.horizon_days;

  return (
    <section className="surface p-4" aria-labelledby="summary-title" data-testid="price-summary">
      <header className="flex items-start gap-2">
        <div className="min-w-0 flex-1 leading-tight">
          <h2 id="summary-title" className="text-base">
            {name}
            {hi && hi !== name && <span lang="hi"> · {hi}</span>}
          </h2>
          <p className="muted truncate text-xs">{place}</p>
        </div>
        {mark && (
          <span className={`${mark.className} shrink-0`}>
            <Icon name={mark.icon} className="h-3.5 w-3.5" />
            {mark.en} · {mark.hi}
          </span>
        )}
      </header>

      <p className="mt-3 flex flex-wrap items-baseline gap-x-2">
        <span className="text-3xl font-bold tabular-nums text-navy-800 dark:text-white">
          {/* Rolls to the new figure when the crop or place changes. */}
          <AnimatedNumber value={latest.modal_price} format={(v) => `₹${rupees(v)}`} />
        </span>
        <span className="muted text-sm">per quintal · प्रति क्विंटल</span>
      </p>
      <p className="mt-1 flex flex-wrap items-center gap-2">
        <span className="chip-mandi tabular-nums" lang="hi">
          ₹{(Number(latest.modal_price) / 100 || 0).toFixed(2)}/किलो
        </span>
        <span className="muted text-xs">Latest · ताज़ा: {shortDate(latest.date)}</span>
      </p>

      {ahead && (
        <div className="mt-4 flex items-center justify-between gap-3 rounded-xl bg-soil-50 px-3 py-2.5 dark:bg-white/[0.04]">
          <p className="text-sm leading-tight">
            In {days} days, about
            <span lang="hi" className="muted block text-xs">
              {days} दिन बाद लगभग
            </span>
          </p>
          <p className="text-right leading-tight">
            <span className="block text-lg font-bold tabular-nums" data-testid="summary-ahead">
              <AnimatedNumber value={ahead.value} format={(v) => `₹${rupees(v)}`} />
            </span>
            <span
              className={`inline-flex items-center gap-0.5 text-xs font-semibold ${
                flat
                  ? 'text-soil-600 dark:text-soil-300'
                  : rising
                    ? 'text-mandi-700 dark:text-mandi-300'
                    : 'text-red-700 dark:text-red-300'
              }`}
            >
              <Icon
                name={flat ? 'flat' : rising ? 'arrowUp' : 'arrowDown'}
                className="h-3.5 w-3.5"
              />
              {Math.abs(change).toFixed(1)}%
            </span>
          </p>
        </div>
      )}

      {trend && (
        <div className="mt-4">
          <ConfidenceBar score={trend.confidence} label="Confidence · भरोसा" />
          <p className="muted mt-1 text-xs">
            Lower when prices jump around · भाव जितना ऊपर-नीचे, भरोसा उतना कम
            {trend.samples ? ` · ${trend.samples} days of prices` : ''}
          </p>
        </div>
      )}
    </section>
  );
}

export default function PricePage() {
  const home = useHomePlace();
  const catalog = useCatalog();
  // A mandi tapped on the price board arrives here with its crop and place;
  // otherwise the trend opens on the farmer's own district.
  const [searchParams] = useSearchParams();
  const startState = searchParams.get('state') || home.state;
  const [crop, setCrop] = useState(searchParams.get('crop') || 'Tomato');
  const [state, setState] = useState(startState);
  const [district, setDistrict] = useState(
    searchParams.get('district') || (startState === home.state ? home.district || '' : ''),
  );
  const [days, setDays] = useState(45);
  const [series, setSeries] = useState([]);
  const [trend, setTrend] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [weather, setWeather] = useState(null);
  const [status, setStatus] = useState('idle');
  const [extras, setExtras] = useState('idle');
  const [error, setError] = useState(null);
  const latest = useRef(0);

  // The trend is read per district: with none chosen yet, take the state's first.
  const districts = useMemo(
    () => catalog.states.find((entry) => entry.name === state)?.districts || [],
    [catalog, state],
  );
  useEffect(() => {
    if (!district && districts[0]) setDistrict(districts[0]);
  }, [district, districts]);
  const ready = Boolean(district) || districts.length === 0;

  const load = useCallback(async () => {
    const request = ++latest.current;
    const params = { crop, state, district: district || undefined, days };
    setStatus('loading');
    setError(null);
    try {
      // The series and trend are the page; the forecast and weather enrich it.
      // Settling them separately means one flaky upstream cannot blank the page.
      const [seriesResult, trendResult] = await Promise.all([
        api.priceSeries(params),
        api.priceTrend(params),
      ]);
      if (request !== latest.current) return;
      setSeries(seriesResult.points || []);
      setTrend(trendResult);
      setStatus('ready');
    } catch (caught) {
      if (request !== latest.current) return;
      setError(caught.message);
      setStatus('error');
      return;
    }

    setExtras('loading');
    const [forecastResult, weatherResult] = await Promise.allSettled([
      api.priceForecast({
        crop,
        state,
        district: district || undefined,
        horizon: 7,
      }),
      api.weatherOutlook({ crop, state, district: district || undefined }),
    ]);
    if (request !== latest.current) return;
    setForecast(forecastResult.status === 'fulfilled' ? forecastResult.value : null);
    setWeather(weatherResult.status === 'fulfilled' ? weatherResult.value : null);
    setExtras('ready');
  }, [crop, state, district, days]);

  useEffect(() => {
    if (ready) load();
  }, [load, ready]);

  const entry = catalog.crops.find((item) => item.commodity === crop);
  const name = entry?.labels?.en || crop.split('(')[0].trim();
  const place = [district, state].filter(Boolean).join(', ');
  const firstLoad = status === 'loading' && series.length === 0;

  return (
    <div className="container-page py-4 lg:py-8">
      <PageHeader title="Trends" hi="भाव का रुझान — कब बेचना ठीक रहेगा" />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[320px_minmax(0,1fr)] lg:items-start">
        <div className="space-y-4">
          <form
            aria-label="Crop and place · फसल और जगह"
            className="surface grid grid-cols-2 gap-3 p-4"
            onSubmit={(event) => {
              event.preventDefault();
              load();
            }}
          >
            <label className="col-span-2 block text-sm">
              <span className="label">Crop · फसल</span>
              <CropSelect catalog={catalog} value={crop} onChange={setCrop} />
            </label>

            <label className="block min-w-0 text-sm">
              <span className="label">State · राज्य</span>
              <StateSelect
                catalog={catalog}
                value={state}
                onChange={(next) => {
                  setState(next);
                  setDistrict(catalog.states.find((s) => s.name === next)?.districts[0] || '');
                }}
              />
            </label>

            <label className="block min-w-0 text-sm">
              <span className="label">District · जिला</span>
              <DistrictSelect
                catalog={catalog}
                state={state}
                value={district}
                onChange={setDistrict}
                allowAll={false}
              />
            </label>
          </form>

          {status === 'error' && (
            <ErrorNote
              title="Could not load the trend"
              hi="रुझान नहीं मिल सका। इंटरनेट जाँचकर फिर कोशिश करें।"
              detail={error}
              onRetry={load}
            />
          )}

          {firstLoad ? (
            <div className="skeleton h-56 rounded-2xl" aria-label="Loading · लोड हो रहा है" />
          ) : (
            <PriceSummary
              name={name}
              hi={entry?.labels?.hi}
              place={place}
              series={series}
              trend={trend}
              forecast={forecast}
            />
          )}

          {series.length > 0 && (
            <div className="flex flex-wrap gap-2 print:hidden">
              <ShareButton
                title={`${name} price trend`}
                text={trendText({
                  crop: name,
                  cropHi: entry?.labels?.hi,
                  place,
                  latest: series[series.length - 1],
                  direction: TREND_MARK[trend?.direction]?.en,
                  ahead: forecast?.points?.length
                    ? forecast.points[forecast.points.length - 1].value
                    : null,
                  days: forecast?.points?.length
                    ? (forecast.points[forecast.points.length - 1].horizon ?? forecast.horizon_days)
                    : null,
                })}
                className="btn-ghost min-h-[2.25rem] px-3 py-1.5 text-xs"
              />
            </div>
          )}

          {series.length > 0 && (
            <AskChips crop={crop} cropHi={entry?.labels?.hi} place={place} limit={3} />
          )}
        </div>

        <div className="min-w-0 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="pl-1 text-sm font-semibold">
              Past prices · <span lang="hi">पिछले भाव</span>
            </h2>
            <div
              role="group"
              aria-label="How far back · कितने दिन पीछे"
              className="relative grid grid-cols-3 rounded-xl bg-soil-200/60 p-1 dark:bg-white/[0.06]"
            >
              {/* One thumb that slides to the chosen period. */}
              <span
                aria-hidden="true"
                className="absolute inset-y-1 left-1 w-[calc((100%-0.5rem)/3)] rounded-lg bg-[rgb(var(--surface))] shadow-card transition-transform duration-300 ease-emphasized dark:bg-white/[0.14]"
                style={{
                  transform: `translateX(${Math.max(WINDOWS.findIndex((w) => w.days === days), 0) * 100}%)`,
                }}
              />
              {WINDOWS.map((option) => (
                <button
                  key={option.days}
                  type="button"
                  aria-pressed={days === option.days}
                  aria-label={`${option.en} · ${option.hi}`}
                  onClick={() => setDays(option.days)}
                  className={`relative rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    days === option.days
                      ? 'text-navy-800 dark:text-white'
                      : 'text-soil-600 hover:text-navy-800 dark:text-soil-300 dark:hover:text-white'
                  }`}
                >
                  <span lang="hi">{option.hi}</span>
                </button>
              ))}
            </div>
          </div>

          {firstLoad ? (
            <div className="skeleton h-80 rounded-2xl" />
          ) : (
            <div
              className={
                status === 'loading' ? 'opacity-60 transition-opacity' : 'transition-opacity'
              }
            >
              <TrendChart points={series} trend={trend} crop={name} />
            </div>
          )}

          {firstLoad || (extras === 'loading' && !forecast) ? (
            <div className="skeleton h-80 rounded-2xl" />
          ) : (
            status !== 'error' && <ForecastChart history={series} forecast={forecast} crop={name} />
          )}

          {weather && <WeatherCard weather={weather} />}
        </div>
      </div>
    </div>
  );
}
