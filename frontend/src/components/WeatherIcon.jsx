/**
 * Small animated weather pictures for the supply verdict: rain that falls, a
 * sun that turns, a cloud that drifts past the sun. At rest (reduced motion)
 * each is a plain, readable icon.
 */
function Cloud({ className = '' }) {
  return (
    <path
      d="M12 30c-5 0-8-3-8-7s3-7 7-7c1-5 5-8 10-8 6 0 10 4 11 9h1c4 0 7 3 7 6.5S37 30 33 30H12z"
      className={className}
    />
  );
}

function Sun({ cx = 24, cy = 22, r = 8, rays = true }) {
  return (
    <g>
      {rays && (
        <g className="origin-center-box animate-[spin-slow_12s_linear_infinite]">
          {Array.from({ length: 8 }, (_, i) => (
            <rect
              key={i}
              x={cx - 1.2}
              y={cy - r - 7}
              width="2.4"
              height="5"
              rx="1.2"
              className="fill-harvest-500"
              transform={`rotate(${i * 45} ${cx} ${cy})`}
            />
          ))}
        </g>
      )}
      <circle cx={cx} cy={cy} r={r} className="fill-harvest-400" />
    </g>
  );
}

export default function WeatherIcon({ kind = 'normal', className = 'h-9 w-9' }) {
  return (
    <svg viewBox="0 0 48 44" className={className} aria-hidden="true">
      {kind === 'disruption' && (
        <>
          <Cloud className="fill-sky-300 dark:fill-sky-700" />
          {[14, 22, 30].map((x, index) => (
            <line
              key={x}
              x1={x}
              y1="33"
              x2={x - 2}
              y2="39"
              strokeWidth="2.4"
              strokeLinecap="round"
              className="animate-rain stroke-sky-500"
              style={{ animationDelay: `${index * 0.33}s` }}
            />
          ))}
        </>
      )}
      {kind === 'surplus' && <Sun cx={24} cy={22} r={9} />}
      {kind !== 'disruption' && kind !== 'surplus' && (
        <>
          <Sun cx={30} cy={16} r={7} />
          <g className="animate-[float_5s_ease-in-out_infinite]">
            <Cloud className="fill-white stroke-soil-200 dark:fill-soil-600 dark:stroke-soil-700" />
          </g>
        </>
      )}
    </svg>
  );
}
