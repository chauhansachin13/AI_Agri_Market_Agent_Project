/**
 * A page's own title. On a phone the navy app bar already names the page, so
 * repeating it in big letters only pushes the content down: the heading stays
 * for screen readers and shows on a wide screen, where the bar holds links.
 */
export default function PageHeader({ title, hi }) {
  return (
    <header className="lg:mb-6">
      <h1 className="sr-only lg:not-sr-only lg:text-2xl">{title}</h1>
      {hi && (
        <p lang="hi" className="muted hidden text-sm lg:block">
          {hi}
        </p>
      )}
    </header>
  );
}
