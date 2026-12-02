import React from 'react';
import { MotionConfig } from 'framer-motion';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';

import App from './App.jsx';
import { AuthProvider } from './context/AuthContext.jsx';
import { QueryProvider } from './context/QueryContext.jsx';
import { SnackbarProvider } from './context/SnackbarContext.jsx';
import { installRipple } from './motion/ripple.js';
import './index.css';

// The tap ripple on every button and tappable row, from one listener.
installRipple();

// Registered after load so it never competes with first paint. Failure is
// non-fatal: the app works online without it, it only adds offline support.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      /* offline support is an enhancement, not a requirement */
    });
  });
} else if ('serviceWorker' in navigator) {
  // A worker left behind by a production build on the same port would keep
  // serving that build's cached shell over the dev server's modules.
  navigator.serviceWorker.getRegistrations().then((registrations) => {
    registrations.forEach((registration) => registration.unregister());
  });
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    {/* Honour the OS "reduce motion" setting: framer-motion does not do this
        on its own, and entrance animations that start at opacity 0 would
        otherwise leave content invisible for anyone who has asked for less
        movement. With this, those users get the content immediately. */}
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <AuthProvider>
          <QueryProvider>
            <SnackbarProvider>
              <App />
            </SnackbarProvider>
          </QueryProvider>
        </AuthProvider>
      </BrowserRouter>
    </MotionConfig>
  </React.StrictMode>,
);
