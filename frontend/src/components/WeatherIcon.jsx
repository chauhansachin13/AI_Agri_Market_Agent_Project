import Icon from './Icon.jsx';

/** The supply verdict's weather, as a plain icon in a tinted circle. */
const LOOK = {
  disruption: { name: 'rain', tone: 'bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300' },
  surplus: { name: 'sun', tone: 'bg-harvest-100 text-harvest-700 dark:bg-harvest-500/15 dark:text-harvest-300' },
  normal: { name: 'partly', tone: 'bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200' },
};

export default function WeatherIcon({ kind = 'normal' }) {
  const look = LOOK[kind] || LOOK.normal;
  return (
    <span aria-hidden="true" className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${look.tone}`}>
      <Icon name={look.name} className="h-5 w-5" />
    </span>
  );
}
