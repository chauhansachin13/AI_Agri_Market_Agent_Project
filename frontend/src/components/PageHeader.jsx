/**
 * A page's own heading, for screen readers. The bar at the top already names
 * the page on every screen — the navy app bar on a phone, the header beside
 * the sidebar on a wide screen — so showing it again would only repeat it.
 */
export default function PageHeader({ title, hi }) {
  return (
    <h1 className="sr-only">
      {title}
      {hi ? ` · ${hi}` : ''}
    </h1>
  );
}
