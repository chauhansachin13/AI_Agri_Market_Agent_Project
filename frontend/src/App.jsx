import { Component, Suspense, lazy } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import BottomNav from './components/BottomNav.jsx';
import Footer from './components/Footer.jsx';
import Navbar from './components/Navbar.jsx';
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

// While a page's code arrives: a seedling pushing up, not a spinner.
const PageFallback = () => (
  <div className="flex flex-col items-center gap-3 p-16 text-sm" role="status">
    <svg aria-hidden="true" width="44" height="52" viewBox="0 0 44 52">
      <path d="M4 50 H40" className="stroke-harvest-600/60" strokeWidth="3" strokeLinecap="round" />
      <g className="origin-base animate-grow">
        <path d="M22 50 V22" className="stroke-mandi-600" strokeWidth="3" strokeLinecap="round" />
        <path d="M22 30 C10 30 6 20 6 14 C16 14 22 20 22 30 Z" className="fill-mandi-500" />
        <path d="M22 24 C34 24 38 14 38 8 C28 8 22 14 22 24 Z" className="fill-mandi-400" />
      </g>
    </svg>
    <span className="opacity-60">Loading… लोड हो रहा है…</span>
  </div>
);

function RequireAuth({ children }) {
  const { isAuthenticated, loading } = useAuth();
  // Redirecting before the stored session has been validated would bounce a
  // signed-in farmer to the login page on every hard refresh.
  if (loading) return <div className="p-12 text-center text-sm opacity-60">Loading…</div>;
  return isAuthenticated ? children : <Navigate to="/login" replace />;
}

export default function App() {
  const location = useLocation();
  return (
    // On phones the bottom bar covers the last few lines, so the page ends above it.
    <div className="flex min-h-screen flex-col pb-[calc(3.75rem+env(safe-area-inset-bottom))] lg:pb-0">
      <Navbar />
      <main className="flex-1">
        <RouteErrorBoundary>
          <Suspense fallback={<PageFallback />}>
          {/* Keyed by page, so each page arrives with a short rise. */}
          <div key={location.pathname} className="animate-page-in">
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
  );
}
