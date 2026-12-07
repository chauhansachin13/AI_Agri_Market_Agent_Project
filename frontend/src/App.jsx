import { Component, Suspense, lazy, useEffect } from 'react';
import { Navigate, Route, Routes, useLocation, useNavigationType } from 'react-router-dom';

import BottomNav from './components/BottomNav.jsx';
import Footer from './components/Footer.jsx';
import Navbar from './components/Navbar.jsx';
import Sidebar from './components/Sidebar.jsx';
import TopBar from './components/TopBar.jsx';
import HomePage from './pages/HomePage.jsx';
import { useAuth } from './context/AuthContext.jsx';

// The landing page loads eagerly; everything else is split out. The charting
// library alone is a large share of the bundle, and a farmer on a rural
// connection should not download it just to read the home page.
//
// A chunk can fail to load when the page was opened from an older build (a
// redeploy replaced the hashed file) or the network dropped. One reload picks
// up the current build; if that also fails, RouteErrorBoundary says so instead
// of leaving a blank screen.
const RELOAD_KEY = 'agri.chunkReload';

function lazyRoute(load) {
  return lazy(() =>
    load()
      .then((module) => {
        try {
          sessionStorage.removeItem(RELOAD_KEY);
        } catch {
          /* storage disabled: nothing to clear */
        }
        return module;
      })
      .catch((error) => {
        let reloaded = true;
        try {
          reloaded = sessionStorage.getItem(RELOAD_KEY) === '1';
          if (!reloaded) sessionStorage.setItem(RELOAD_KEY, '1');
        } catch {
          /* without storage, never auto-reload: it could loop */
        }
        if (!reloaded && navigator.onLine) {
          window.location.reload();
          return new Promise(() => {});
        }
        throw error;
      }),
  );
}

const ChatPage = lazyRoute(() => import('./pages/ChatPage.jsx'));
const AlertsPage = lazyRoute(() => import('./pages/AlertsPage.jsx'));
const Dashboard = lazyRoute(() => import('./pages/Dashboard.jsx'));
const PricePage = lazyRoute(() => import('./pages/PricePage.jsx'));
const MarketplacePage = lazyRoute(() => import('./pages/MarketplacePage.jsx'));
const LoginPage = lazyRoute(() => import('./pages/LoginPage.jsx'));
const ProfilePage = lazyRoute(() => import('./pages/ProfilePage.jsx'));
const AccuracyPage = lazyRoute(() => import('./pages/AccuracyPage.jsx'));

class RouteErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { failed: false };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="mx-auto max-w-md px-6 py-20 text-center">
        <p className="text-lg font-semibold">This page could not load.</p>
        <p className="mt-1 text-sm opacity-70">पेज लोड नहीं हो सका। इंटरनेट जाँच कर फिर कोशिश करें।</p>
        <button
          type="button"
          className="btn-primary mt-6"
          onClick={() => window.location.reload()}
        >
          Try again · फिर कोशिश करें
        </button>
      </div>
    );
  }
}

const PageFallback = () => (
  <div className="flex flex-col items-center gap-3 p-16 text-sm" role="status">
    <span
      aria-hidden="true"
      className="h-8 w-8 animate-spin rounded-full border-[3px] border-navy-100 border-t-navy-600 dark:border-navy-800 dark:border-t-navy-200"
    />
    <span className="muted">Loading… लोड हो रहा है…</span>
  </div>
);

function RequireAuth({ children }) {
  const { isAuthenticated, loading } = useAuth();
  // Redirecting before the stored session has been validated would bounce a
  // signed-in farmer to the login page on every hard refresh.
  if (loading) return <div className="p-12 text-center text-sm opacity-60">Loading…</div>;
  return isAuthenticated ? children : <Navigate to="/login" replace />;
}

// A new page opens at its top, as an app's screens do. Going back keeps the
// place the browser remembered.
function useScrollToTop() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  useEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0);
  }, [pathname, navigationType]);
}

export default function App() {
  useScrollToTop();
  const { pathname } = useLocation();
  return (
    <>
      {/* The first Tab press on any page offers to skip the bars. */}
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60] focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:text-navy-800 focus:shadow-lift"
      >
        Skip to content · <span lang="hi">सीधे पन्ने पर जाएँ</span>
      </a>
      {/* On a wide screen the pages sit beside a fixed rail or drawer. */}
      <Sidebar />
      {/* On phones the floating bottom bar would cover the last few lines,
          so every page ends above it. */}
      <div className="flex min-h-screen flex-col pb-[calc(5.5rem+env(safe-area-inset-bottom))] lg:pb-0 lg:pl-20 xl:pl-60">
        <Navbar />
        <TopBar />
        <main id="main" tabIndex={-1} className="flex-1 outline-none">
          <RouteErrorBoundary>
            <Suspense fallback={<PageFallback />}>
              {/* Each page rises in a few pixels as it opens: transform and
                  opacity only, over a third of a second. */}
              <div key={pathname} className="animate-page-enter">
                <Routes>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/chat" element={<ChatPage />} />
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/prices" element={<PricePage />} />
                  <Route path="/alerts" element={<AlertsPage />} />
                  <Route path="/market" element={<MarketplacePage />} />
                  <Route path="/accuracy" element={<AccuracyPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route
                    path="/profile"
                    element={
                      <RequireAuth>
                        <ProfilePage />
                      </RequireAuth>
                    }
                  />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </div>
            </Suspense>
          </RouteErrorBoundary>
        </main>
        <Footer />
        <BottomNav />
      </div>
    </>
  );
}
