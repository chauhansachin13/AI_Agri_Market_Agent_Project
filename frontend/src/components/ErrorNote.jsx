import Icon from './Icon.jsx';

/** Something did not load: say what, in both languages, and offer to try again. */
export default function ErrorNote({ title, hi, detail, onRetry }) {
  return (
    <div role="alert" className="surface flex animate-rise-in items-start gap-3 p-4 text-sm">
      <Icon name="alert" className="mt-0.5 h-5 w-5 shrink-0 text-red-600 dark:text-red-400" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{title}</p>
        {hi && (
          <p lang="hi" className="muted text-xs">
            {hi}
          </p>
        )}
        {detail && <p className="muted mt-1 break-words text-xs">{detail}</p>}
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="btn-ghost min-h-0 shrink-0 px-3 py-1.5 text-xs"
        >
          Try again · फिर से
        </button>
      )}
    </div>
  );
}
