import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Lists every file the build emits, so the service worker can cache the whole
// app at install. Without it only the shell was cached, and a route never
// opened online had no code offline: navigating to it gave a blank page.
function precacheManifest() {
  return {
    name: 'precache-manifest',
    apply: 'build',
    generateBundle(_options, bundle) {
      const files = Object.keys(bundle).filter((name) => !name.endsWith('.map'));
      this.emitFile({
        type: 'asset',
        fileName: 'precache-manifest.json',
        source: JSON.stringify(files),
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), precacheManifest()],
  server: {
    port: 5173,
    proxy: {
      // Keeps the browser on a single origin in development, so no CORS
      // preflight is needed against the gateway.
      '/api': {
        target: process.env.VITE_API_PROXY || 'http://localhost:5000',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.js',
  },
});
