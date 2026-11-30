import Icon from '../Icon.jsx';

// IMD's thresholds: 2.5 mm is the floor of "light rain", 64.5 mm of "heavy".
const RAIN_MM = 2.5;
const HEAVY_MM = 64.5;
const HOT_C = 40;

/**
 * What the next three days' weather means for the work in hand. Simple,
 * conservative rules a farmer would apply themselves: do not spray or dry a
 * cut crop when rain is coming, do not take produce out in heavy rain, and
 * spray only in the cool of the day in a heat wave.
 */
export function adviceFrom(days = []) {
  const next = days.slice(0, 3);
  if (!next.length) return null;
  const rain = next.reduce((sum, day) => sum + (Number(day.rainfall_mm) || 0), 0);
  const dry = rain < RAIN_MM;
  const heavy = next.some((day) => day.rainfall_mm >= HEAVY_MM);
  const hot = next.some((day) => day.max_temp_c >= HOT_C);

  let message;
  if (dry) {
    message = 'अगले 3 दिन बारिश नहीं। छिड़काव, कटाई और सुखाने के लिए अच्छे दिन।';
    if (hot) message += ' दोपहर की तेज़ गर्मी में छिड़काव न करें।';
  } else {
    message = `अगले 3 दिन में लगभग ${Math.round(rain)} मिमी बारिश के आसार। छिड़काव और कटी फसल सुखाना टालें।`;
    if (heavy) message += ' भारी बारिश में उपज मंडी न ले जाएँ।';
  }

  return {
    dry,
    message,
    tasks: [
      { key: 'spray', icon: 'droplet', hi: 'छिड़काव', good: dry, status: !dry ? 'रुकें' : hot ? 'सुबह-शाम' : 'अच्छा' },
      { key: 'harvest', icon: 'sun', hi: 'कटाई-सुखाई', good: dry, status: dry ? 'अच्छा' : 'रुकें' },
      { key: 'mandi', icon: 'truck', hi: 'मंडी ले जाना', good: !heavy, status: heavy ? 'रुकें' : 'ठीक' },
    ],
  };
}

const weekday = new Intl.DateTimeFormat('hi-IN', { weekday: 'short' });

function dayLabel(iso, index) {
  if (index === 0) return 'आज';
  if (index === 1) return 'कल';
  const date = new Date(`${iso}T00:00:00`);
  return Number.isNaN(date.getTime()) ? iso : weekday.format(date);
}

function dayIcon(day) {
  if (day.rainfall_mm >= RAIN_MM) return 'rain';
  if (day.rainfall_mm > 0) return 'partly';
  return 'sun';
}

export default function FarmingAdvice({ weather }) {
  const advice = adviceFrom(weather?.days);
  if (!advice) return null;

  return (
    <section className="surface p-4" aria-labelledby="advice-title">
      <header className="flex items-center gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-mandi-100 text-mandi-700 dark:bg-mandi-500/15 dark:text-mandi-300">
          <Icon name="sprout" />
        </span>
        <div className="leading-tight">
          <h2 id="advice-title" className="text-base" lang="hi">खेती की सलाह</h2>
          <p className="muted text-xs" lang="hi">मौसम के हिसाब से</p>
        </div>
      </header>

      <p
        lang="hi"
        className={`mt-3 flex gap-2 rounded-xl px-3 py-2.5 text-sm ${
          advice.dry
            ? 'bg-mandi-50 text-mandi-900 dark:bg-mandi-500/10 dark:text-mandi-100'
            : 'bg-amber-50 text-amber-900 dark:bg-amber-500/10 dark:text-amber-100'
        }`}
      >
        <Icon name={advice.dry ? 'checkCircle' : 'alert'} className="mt-0.5 h-4 w-4 shrink-0" />
        {advice.message}
      </p>

      <ul className="mt-3 grid grid-cols-3 gap-2">
        {advice.tasks.map((task) => (
          <li
            key={task.key}
            className={`rounded-xl px-2 py-2.5 text-center ${
              task.good ? 'bg-mandi-50 dark:bg-mandi-500/10' : 'bg-amber-50 dark:bg-amber-500/10'
            }`}
          >
            <Icon
              name={task.icon}
              className={`mx-auto h-5 w-5 ${task.good ? 'text-mandi-700 dark:text-mandi-300' : 'text-amber-700 dark:text-amber-300'}`}
            />
            <p className="mt-1 text-xs" lang="hi">{task.hi}</p>
            <p
              className={`text-xs font-bold ${task.good ? 'text-mandi-700 dark:text-mandi-300' : 'text-amber-700 dark:text-amber-300'}`}
              lang="hi"
            >
              {task.status}
            </p>
          </li>
        ))}
      </ul>

      <ul className="mt-4 grid grid-cols-3 border-t pt-3 text-center" aria-label="Next three days · अगले तीन दिन">
        {weather.days.slice(0, 3).map((day, index) => (
          <li key={day.day} className="text-xs">
            <p className="font-semibold" lang="hi">{dayLabel(day.day, index)}</p>
            <Icon name={dayIcon(day)} className="mx-auto my-1.5 h-6 w-6 text-harvest-600 dark:text-harvest-300" />
            <p className="font-semibold tabular-nums">
              {Math.round(day.max_temp_c)}° <span className="muted font-normal">{Math.round(day.min_temp_c)}°</span>
            </p>
            <p className="muted" lang="hi">बारिश {Math.round(day.rainfall_mm)} मिमी</p>
          </li>
        ))}
      </ul>

      {!weather.live && (
        <p className="muted mt-3 text-[0.7rem]" lang="hi">
          यह इस मौसम का सामान्य अनुमान है, लाइव पूर्वानुमान नहीं।
        </p>
      )}
    </section>
  );
}
