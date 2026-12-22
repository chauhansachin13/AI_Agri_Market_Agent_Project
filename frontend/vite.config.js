import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The line in public/sw.js that names its caches; the build writes its id there.
const BUILD_ID_LINE = /const BUILD_ID = '[^']*';/g;

/** An id for everything a build wrote: the same code gives the same id. */
function buildId(bundle, publicDir) {
  const hash = createHash('sha256');
  const add = (name, content) => hash.update(`${name}\0`).update(content).update('\0');
  for (const name of Object.keys(bundle).sort()) {
    const file = bundle[name];
    add(name, file.type === 'chunk' ? file.code : file.source);
  }
  if (publicDir && fs.existsSync(publicDir)) {
    for (const name of fs.readdirSync(publicDir, { recursive: true }).sort()) {
      const file = path.join(publicDir, name);
      if (fs.statSync(file).isFile()) add(`public/${name}`, fs.readFileSync(file));
    }
  }
  return hash.digest('hex').slice(0, 12);
}

// What the service worker reads from the build.
export function serviceWorkerFiles() {
  let publicDir;
  return {
    name: 'service-worker-files',
    apply: 'build',
    configResolved(config) {
      publicDir = config.publicDir;
    },
    // Lists every file the build emits, so the service worker can cache the
    // whole app. Without it only the shell was cached, and a route never opened
    // online had no code offline: navigating to it gave a blank page. Plain
    // files only: the gateway picks a .br or .gz copy per request itself.
    generateBundle(_options, bundle) {
      const files = Object.keys(bundle).filter((name) => !/\.(map|br|gz)$/.test(name));
      this.emitFile({
        type: 'asset',
        fileName: 'precache-manifest.json',
        source: JSON.stringify(files),
      });
    },
    // Names the worker's shell cache after this build, so a deploy that
    // changes anything starts a fresh cache and drops the last build's files.
    writeBundle(options, bundle) {
      const worker = path.join(options.dir, 'sw.js');
      if (!fs.existsSync(worker)) return;
      const source = fs.readFileSync(worker, 'utf8');
      // Unstamped, every deploy would reuse one cache, and nothing would say so.
      if (source.match(BUILD_ID_LINE)?.length !== 1) {
        throw new Error('public/sw.js must declare its BUILD_ID once, as a quoted string');
      }
      const id = buildId(bundle, publicDir);
      fs.writeFileSync(worker, source.replace(BUILD_ID_LINE, `const BUILD_ID = '${id}';`));
    },
  };
}

// Brotli and gzip copies of each hashed JS and CSS file, made once at build
// time at the strongest setting. The gateway sends them as they are, so a
// phone downloads 3-4x fewer bytes and the server does no work per request.
export function precompress() {
  let assetsDir;
  return {
    name: 'precompress',
    apply: 'build',
    configResolved(config) {
      assetsDir = config.build.assetsDir;
    },
    // From the files this build wrote, so a stale file is never compressed.
    writeBundle(options, bundle) {
      for (const name of Object.keys(bundle)) {
        if (!name.startsWith(`${assetsDir}/`) || !/\.(js|css)$/.test(name)) continue;
        const file = path.join(options.dir, name);
        const source = fs.readFileSync(file);
        fs.writeFileSync(`${file}.br`, zlib.brotliCompressSync(source, {
          params: {
            [zlib.constants.BROTLI_PARAM_QUALITY]: 11,
            [zlib.constants.BROTLI_PARAM_SIZE_HINT]: source.length,
          },
        }));
        fs.writeFileSync(`${file}.gz`, zlib.gzipSync(source, { level: 9 }));
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), serviceWorkerFiles(), precompress()],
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
