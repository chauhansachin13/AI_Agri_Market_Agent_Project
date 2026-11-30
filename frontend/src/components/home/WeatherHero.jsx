import { useAuth } from '../../context/AuthContext.jsx';
import Icon from '../Icon.jsx';

/**
 * The top of the home screen: who you are, today's weather where you farm,
 * and a small picture of the fields. A still illustration, not an animation.
 */
const PLACE_HI = {
  Patna: 'पटना', Pune: 'पुणे', Kolkata: 'कोलकाता', Chennai: 'चेन्नई',
  Bihar: 'बिहार', Maharashtra: 'महाराष्ट्र', 'West Bengal': 'पश्चिम बंगाल', 'Tamil Nadu': 'तमिलनाडु',
};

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

export default function WeatherHero({ weather, place, status }) {
  const { user } = useAuth();
  const today = weather?.days?.[0];
  const sky = condition(today);
  const name = user?.name?.split(' ')[0] || 'किसान भाई';
  const where = PLACE_HI[place.district] || place.district || PLACE_HI[place.state] || place.state;

  return (
    <section
      aria-label="Today's weather · आज का मौसम"
      className="relative overflow-hidden rounded-2xl bg-sky-100 shadow-card dark:bg-navy-900"
    >
      {/* The sun by day, the moon by night: a picture, not a forecast. */}
      <span aria-hidden="true" className="absolute right-6 top-5 h-12 w-12 rounded-full bg-harvest-300 dark:hidden" />
      <span aria-hidden="true" className="absolute right-6 top-5 hidden h-10 w-10 rounded-full bg-amber-100 shadow-[inset_-10px_-4px_0_0_theme(colors.navy.900)] dark:block" />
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
            <p className="text-5xl font-bold tabular-nums leading-none">{Math.round(today.max_temp_c)}°</p>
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
        {weather && !weather.live && <span className="opacity-70">· अनुमान, लाइव नहीं</span>}
      </p>
    </section>
  );
}
