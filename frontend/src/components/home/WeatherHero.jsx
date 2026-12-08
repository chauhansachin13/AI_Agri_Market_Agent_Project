import { useAuth } from '../../context/AuthContext.jsx';
import { placeHi } from '../../data/placeNames.js';
import AnimatedNumber from '../AnimatedNumber.jsx';
import Icon from '../Icon.jsx';

/**
 * The top of the home screen: who you are, today's weather where you are
 * (or where you farm, if the browser cannot say), and a small picture of the
 * fields. The sky moves a little, as a weather app's does — the sun's rays
 * turn, clouds drift, rain falls on a rainy day — on plain HTML layers the
 * compositor animates, never on the SVG paths.
 */

function greeting(hour) {
  if (hour >= 5 && hour < 12) return 'सुप्रभात';
  if (hour >= 17 && hour < 21) return 'शुभ संध्या';
  return 'नमस्ते';
}

/** Today's weather in a word, from the forecast's own figures. */
export function condition(day) {
  if (!day) return null;
  if (day.rainfall_mm >= 2.5) return { icon: 'rain', hi: 'बारिश के आसार' };
  if (day.max_temp_c >= 38) return { icon: 'sun', hi: 'तेज़ धूप' };
  if (day.rainfall_mm > 0) return { icon: 'partly', hi: 'हल्के बादल' };
  return { icon: 'sun', hi: 'साफ़ मौसम' };
}

// Short rays around the sun, turned very slowly.
function SunRays() {
  return (
    <svg aria-hidden="true" viewBox="0 0 80 80" className="h-full w-full">
      <g className="stroke-harvest-400/80" strokeWidth="3" strokeLinecap="round">
        {Array.from({ length: 8 }, (_, i) => {
          const angle = (i * Math.PI) / 4;
          const x1 = 40 + Math.cos(angle) * 30;
          const y1 = 40 + Math.sin(angle) * 30;
          const x2 = 40 + Math.cos(angle) * 37;
          const y2 = 40 + Math.sin(angle) * 37;
          return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} />;
        })}
      </g>
    </svg>
  );
}

// A flat cloud: three overlapping rounded blocks. The drift is on an inner
// layer, so a size or position transform on the outer one is kept.
function Cloud({ className, drift }) {
  return (
    <span aria-hidden="true" className={`absolute block ${className}`}>
      <span className="relative block h-6 w-16 animate-drift" style={drift}>
        <span className="absolute bottom-0 left-0 h-4 w-16 rounded-full bg-white/90 dark:bg-white/10" />
        <span className="absolute bottom-1.5 left-3 h-5 w-7 rounded-full bg-white/90 dark:bg-white/10" />
        <span className="absolute bottom-1 left-7 h-4 w-6 rounded-full bg-white/90 dark:bg-white/10" />
      </span>
    </span>
  );
}

const RAIN_DROPS = [8, 17, 26, 35, 44, 53, 62, 71, 80, 89];

function Fields() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 400 110"
      preserveAspectRatio="xMidYMax slice"
      className="absolute inset-x-0 bottom-0 h-24 w-full"
    >
      <path d="M0 62 C70 40 130 48 190 56 C260 66 320 36 400 48 V110 H0 Z" className="fill-mandi-300/70 dark:fill-mandi-900/70" />
      <path d="M0 82 C90 64 170 70 250 78 C320 85 360 72 400 74 V110 H0 Z" className="fill-mandi-500/70 dark:fill-mandi-800/80" />
      <path d="M0 96 C120 88 260 92 400 90 V110 H0 Z" className="fill-harvest-300 dark:fill-mandi-950" />
      <g className="stroke-harvest-500/70 dark:stroke-mandi-700" strokeWidth="1.5" strokeLinecap="round">
        {Array.from({ length: 26 }, (_, i) => (
          <path key={i} d={`M${8 + i * 15.5} 108 l2 -8`} />
        ))}
      </g>
      <g className="fill-navy-800/80 dark:fill-black/60">
        <path d="M300 60 l14 -11 14 11 v12 h-28 z" />
        <rect x="337" y="50" width="3" height="22" />
        <circle cx="338.5" cy="48" r="9" className="fill-mandi-700/80 dark:fill-mandi-900" />
      </g>
      <rect x="310" y="63" width="7" height="9" className="fill-harvest-300 dark:fill-amber-300" />
    </svg>
  );
}

export default function WeatherHero({ weather, place, status, here = false }) {
  const { user } = useAuth();
  const today = weather?.days?.[0];
  const sky = condition(today);
  const name = user?.name?.split(' ')[0] || 'किसान भाई';
  // At the browser's position the forecast names the nearest district.
  const shown = here ? { state: weather?.state, district: weather?.district } : place;
  const named = placeHi(shown.district) || placeHi(shown.state);
  const where = named || 'आपकी जगह';

  return (
    <section
      aria-label="Today's weather · आज का मौसम"
      className="relative overflow-hidden rounded-2xl bg-sky-100 shadow-card dark:bg-navy-900"
    >
      {/* The sun by day, the moon by night: a picture, not a forecast. */}
      <span aria-hidden="true" className="absolute right-6 top-5 h-12 w-12 animate-sun-rise dark:hidden">
        <span className="absolute -inset-4 block animate-slow-spin">
          <SunRays />
        </span>
        <span className="absolute inset-0 rounded-full bg-harvest-300" />
      </span>
      <span aria-hidden="true" className="absolute right-6 top-5 hidden h-10 w-10 animate-sun-rise rounded-full bg-amber-100 shadow-[inset_-10px_-4px_0_0_theme(colors.navy.900)] dark:block" />
      <Cloud className="right-24 top-8" drift={{ animationDuration: '9s' }} />
      <Cloud
        className="right-2 top-[4.5rem] scale-75"
        drift={{ animationDuration: '12s', animationDelay: '-4s' }}
      />
      {sky?.icon === 'rain' && (
        <span aria-hidden="true" className="absolute inset-x-0 top-14 block h-16">
          {RAIN_DROPS.map((left, i) => (
            <span
              key={left}
              className="absolute top-0 block h-3 w-0.5 animate-rain rounded-full bg-sky-600/60 dark:bg-sky-300/50"
              style={{ left: `${left}%`, animationDelay: `${(i % 5) * 0.21}s` }}
            />
          ))}
        </span>
      )}
      <Fields />

      <div className="relative px-4 pb-28 pt-4 text-navy-900 dark:text-white">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-base font-bold text-navy-800 shadow-sm">
            {name.slice(0, 1)}
          </span>
          <div className="leading-tight">
            <p className="text-sm opacity-80" lang="hi">{greeting(new Date().getHours())}</p>
            <p className="font-semibold">{name}</p>
          </div>
        </div>

        {status === 'loading' && <div className="skeleton mt-4 h-14 w-48" aria-label="Loading weather" />}

        {today && sky && (
          <div className="mt-3 flex items-end gap-3">
            <p className="text-5xl font-bold tabular-nums leading-none">
              {/* Counts up to today's figure as the card opens. */}
              <AnimatedNumber
                value={Math.round(today.max_temp_c)}
                fromOnMount={Math.round(today.max_temp_c) - 8}
                duration={800}
              />
              °
            </p>
            <div className="pb-1 leading-tight">
              <p className="flex items-center gap-1.5 font-semibold" lang="hi">
                <Icon name={sky.icon} className="h-4 w-4" />
                {sky.hi}
              </p>
              <p className="text-xs opacity-80" lang="hi">
                न्यूनतम {Math.round(today.min_temp_c)}° · बारिश {Math.round(today.rainfall_mm)} मिमी
              </p>
            </div>
          </div>
        )}

        {status === 'failed' && (
          <p className="mt-4 text-sm opacity-80" lang="hi">
            मौसम की जानकारी अभी नहीं मिल पाई।
          </p>
        )}
      </div>

      <p className="absolute bottom-2 left-4 flex items-center gap-1.5 rounded-full bg-white/85 px-2.5 py-1 text-xs font-medium text-navy-800 dark:bg-black/40 dark:text-white" lang="hi">
        <Icon name="pin" className="h-3.5 w-3.5" />
        मौसम: {where}
        {here && named && <span className="opacity-70">· आपकी जगह</span>}
        {weather && !weather.live && <span className="opacity-70">· अनुमान, लाइव नहीं</span>}
      </p>
    </section>
  );
}
