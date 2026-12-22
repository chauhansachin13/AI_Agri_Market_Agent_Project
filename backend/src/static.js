import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import express from 'express';

import { wakeIfIdle } from './services/aiClient.js';

const here = path.dirname(fileURLToPath(import.meta.url));

const IMMUTABLE = 'public, max-age=31536000, immutable';

// The copies the frontend build writes beside each script and stylesheet, best
// first: brotli is the smaller, so it wins whenever the browser takes both.
const ENCODED_COPIES = [
  { coding: 'br', suffix: '.br' },
  { coding: 'gzip', suffix: '.gz' },
];

/**
 * Locations the built frontend might be in.
 *
 * The repo layout puts it beside the backend; the Docker image copies it in
 * next to the server. Checking both means one image and one checkout behave
 * identically without a build-time flag.
 */
const CANDIDATES = [
  process.env.FRONTEND_DIST,
  path.resolve(here, '../../frontend/dist'),
  path.resolve(here, '../public'),
].filter(Boolean);

export function findFrontendBuild() {
  for (const candidate of CANDIDATES) {
    if (fs.existsSync(path.join(candidate, 'index.html'))) return candidate;
  }
  return null;
}

/**
 * The encoded copies an Accept-Encoding header allows, best first. A coding
 * it does not name is allowed only through `*`, and q=0 refuses one. No
 * header at all means plain: a client that sends none (curl, a health probe)
 * may not be able to decode anything.
 */
export function acceptedCopies(header) {
  const weights = new Map();
  for (const entry of String(header || '').toLowerCase().replace(/\s+/g, '').split(',')) {
    const [coding, ...params] = entry.split(';');
    if (!coding) continue;
    const q = params.find((param) => param.startsWith('q='));
    weights.set(coding === 'x-gzip' ? 'gzip' : coding, q === undefined ? 1 : Number(q.slice(2)));
  }
  const weight = (coding) => (weights.has(coding) ? weights.get(coding) : weights.get('*'));
  return ENCODED_COPIES.filter(({ coding }) => weight(coding) > 0);
}

const isFile = (file) => fs.promises.stat(file).then((stat) => stat.isFile(), () => false);

/**
 * Serve the build's brotli or gzip copy of a hashed asset to a browser that
 * takes it, so the scripts and styles cross the network at about a quarter of
 * their size. Anything else falls through to express.static unchanged.
 */
function precompressedAssets(assetsDir) {
  const { mime } = express.static;

  async function serve(req, res, next) {
    if (req.method !== 'GET' && req.method !== 'HEAD') return next();

    let file;
    try {
      file = path.join(assetsDir, decodeURIComponent(req.path));
    } catch {
      return next(); // a malformed escape: express.static answers it
    }
    if (!file.startsWith(assetsDir + path.sep) || !(await isFile(file))) return next();

    // Even the plain file varies by Accept-Encoding once copies exist.
    res.vary('Accept-Encoding');
    for (const { coding, suffix } of acceptedCopies(req.headers['accept-encoding'])) {
      if (!(await isFile(file + suffix))) continue;

      const headersBefore = new Set(res.getHeaderNames());
      const statusBefore = res.statusCode;
      // The original's type, as express.static would send it, not the copy's.
      const type = mime.lookup(file);
      const charset = mime.charsets.lookup(type);
      res.setHeader('Content-Type', charset ? `${type}; charset=${charset}` : type);
      res.setHeader('Content-Encoding', coding);
      res.setHeader('Cache-Control', IMMUTABLE);
      return res.sendFile(file + suffix, (error) => {
        if (!error || res.headersSent) return;
        // Take back all the copy set (its coding, ETag, Last-Modified and any
        // range), so the plain file goes out exactly as express.static sends
        // it, with its own validators.
        for (const name of res.getHeaderNames()) {
          if (!headersBefore.has(name)) res.removeHeader(name);
        }
        res.statusCode = statusBefore;
        next();
      });
    }
    return next();
  }

  return (req, res, next) => serve(req, res, next).catch(next);
}

/**
 * Serve the single-page app from the gateway.
 *
 * Doing this means the whole product is one origin on one port: no CORS
 * preflight, no second server to start, and the URL a farmer is given is the
 * URL that serves both the page and its API.
 *
 * Must be mounted *after* the API routes, so `/api/...` is never shadowed by
 * the SPA fallback.
 */
export function mountFrontend(app) {
  const dist = findFrontendBuild();
  if (!dist) return null;

  app.use('/assets', precompressedAssets(path.resolve(dist, 'assets')));

  // Hashed asset filenames are immutable, so they can be cached hard. index.html
  // must not be, or a browser will keep loading an old build's asset names.
  app.use(
    express.static(dist, {
      index: false,
      setHeaders: (res, filePath) => {
        if (filePath.endsWith('index.html')) {
          res.setHeader('Cache-Control', 'no-cache');
          wakeIfIdle();
        } else if (filePath.includes(`${path.sep}assets${path.sep}`)) {
          res.setHeader('Cache-Control', IMMUTABLE);
        }
      },
    }),
  );

  // Client-side routing: any non-API GET that is not a real file is the app.
  app.get(/^(?!\/api\/|\/health).*/, (req, res, next) => {
    if (req.method !== 'GET') return next();
    // sendFile does not run the express.static setHeaders hook, so the shell
    // would otherwise be served with express's default `public, max-age=0`.
    // A stale shell references asset filenames that no longer exist after a
    // deploy, which breaks the page until a hard reload.
    res.setHeader('Cache-Control', 'no-cache');
    // A visitor is arriving: an idle AI service should start before they ask.
    wakeIfIdle();
    return res.sendFile(path.join(dist, 'index.html'));
  });

  return dist;
}
