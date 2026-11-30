import { Link } from 'react-router-dom';

import Icon from './Icon.jsx';

/**
 * What a page shows a visitor who must sign in first: what they get, and the
 * two buttons that get them there. After signing in they come back here.
 */
export default function SignInPrompt({
  icon = 'user',
  title,
  hi,
  children,
  from,
  compact = false,
}) {
  // One row, for a page that is still useful without signing in.
  if (compact) {
    return (
      <section className="surface flex items-center gap-3 p-3" data-testid="sign-in-prompt">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200">
          <Icon name={icon} />
        </span>
        <p className="min-w-0 flex-1 text-sm leading-tight">
          {title}
          {hi && (
            <span lang="hi" className="muted block text-xs">
              {hi}
            </span>
          )}
        </p>
        <Link
          to="/login"
          state={{ from }}
          className="btn-primary min-h-[2.5rem] shrink-0 px-3 py-2 text-xs"
        >
          Sign in · लॉगिन
        </Link>
      </section>
    );
  }

  return (
    <section className="surface p-5 text-center" data-testid="sign-in-prompt">
      <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200">
        <Icon name={icon} />
      </span>
      <h2 className="mt-3 text-base">{title}</h2>
      {hi && (
        <p lang="hi" className="muted text-sm">
          {hi}
        </p>
      )}
      {children && <p className="muted mx-auto mt-2 max-w-sm text-sm">{children}</p>}
      <div className="mx-auto mt-4 flex max-w-xs flex-col gap-2">
        <Link to="/login" state={{ from }} className="btn-primary">
          Sign in · लॉगिन करें
        </Link>
        <Link to="/login" state={{ from, mode: 'register' }} className="btn-ghost">
          New here? Create an account · नया खाता
        </Link>
      </div>
    </section>
  );
}
