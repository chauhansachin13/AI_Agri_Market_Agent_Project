import compression from 'compression';
import cors from 'cors';
import express from 'express';
import rateLimit from 'express-rate-limit';
import helmet from 'helmet';
import morgan from 'morgan';

import { config } from './config/index.js';
import { errorHandler, notFound } from './middleware/errorHandler.js';
import { alertsRouter } from './routes/alerts.js';
import { authRouter } from './routes/auth.js';
import { catalogRouter } from './routes/catalog.js';
import { mandisRouter } from './routes/mandis.js';
import { pricesRouter } from './routes/prices.js';
import { marketplaceRouter } from './routes/marketplace.js';
import { queriesRouter } from './routes/queries.js';
import { usersRouter } from './routes/users.js';
import { whatsappRouter } from './routes/whatsapp.js';
import { health as aiHealth } from './services/aiClient.js';
import { isDatabaseConnected } from './config/db.js';
import { mountFrontend } from './static.js';

/**
 * Which responses the compression middleware may encode: its own rule (a
 * compressible type; one already encoded, like a precompressed asset, is
 * always left alone), except a partial response, whose Content-Range counts
 * bytes of the plain file, and an event stream, which must reach the client
 * as it is written rather than when a compressor's buffer fills.
 */
export function shouldCompress(req, res) {
  if (res.statusCode === 206) return false;
  if (String(res.getHeader('Content-Type') || '').startsWith('text/event-stream')) return false;
  return compression.filter(req, res);
}

export function createApp() {
  const app = express();

  app.set('trust proxy', 1); // so req.ip is the client, not the load balancer
  app.use(
    helmet({
      // Vite emits hashed assets and an inline module preload; the default CSP
      // blocks the latter. Scripts stay restricted to same-origin.
      contentSecurityPolicy: {
        directives: {
          defaultSrc: ["'self'"],
          scriptSrc: ["'self'"],
          styleSrc: ["'self'", "'unsafe-inline'"],
          imgSrc: ["'self'", 'data:'],
          connectSrc: ["'self'"],
          fontSrc: ["'self'", 'data:'],
        },
      },
      crossOriginEmbedderPolicy: false,
    }),
  );
  app.use(
    cors({
      origin: config.corsOrigins,
      credentials: true,
    }),
  );
  // Text over 1 KB goes out compressed: the API's JSON (the crop catalog alone
  // is 35.7 KB plain) and the app shell.
  app.use(compression({ filter: shouldCompress }));
  app.use(
    express.json({
      limit: '256kb',
      // The WhatsApp webhook signature is computed over the exact bytes Meta
      // sent, so the raw body must be kept before JSON parsing rewrites it.
      verify: (req, _res, buffer) => {
        req.rawBody = buffer;
      },
    }),
  );

  if (config.nodeEnv !== 'test') {
    app.use(morgan('tiny'));
  }

  // The API only: one page load fetches the shell, a dozen scripts and the
  // service worker's whole precache, and none of that is worth limiting.
  app.use(
    '/api',
    rateLimit({
      windowMs: config.rateLimitWindowMs,
      max: config.rateLimitMax,
      standardHeaders: true,
      legacyHeaders: false,
    }),
  );

  app.get('/health', async (_req, res) => {
    res.json({
      status: 'ok',
      service: 'agri-market-backend',
      database: isDatabaseConnected() ? 'connected' : 'in-memory',
      aiService: await aiHealth(),
    });
  });

  // Password guessing gets a much smaller budget than the rest of the API.
  // Only failures count, so a farmer who signs in correctly is never held up.
  const signInLimiter = rateLimit({
    windowMs: config.rateLimitWindowMs,
    max: config.signInFailuresMax,
    skipSuccessfulRequests: true,
    standardHeaders: true,
    legacyHeaders: false,
    message: { error: 'Too many failed sign-in attempts. Please wait 15 minutes and try again.' },
  });
  app.use(['/api/auth/login', '/api/auth/register'], signInLimiter);

  // One request to /api/mandis/today can make two price lookups per crop, where
  // the rest of the API makes at most one, so requests to it that make the AI
  // service look prices up get a budget of their own: about what the home
  // screen had when it asked for each crop itself, up to 12 requests a visit.
  // One answered from the gateway's cache is given back, so it costs nothing.
  const todayLimiter = rateLimit({
    windowMs: config.rateLimitWindowMs,
    max: Math.max(1, Math.floor(config.rateLimitMax / 12)),
    skipSuccessfulRequests: true,
    // The route counts the lookups it had to make.
    requestWasSuccessful: (_req, res) => !res.locals.priceLookups,
    standardHeaders: true,
    legacyHeaders: false,
  });
  app.use('/api/mandis/today', todayLimiter);

  app.use('/api/auth', authRouter);
  app.use('/api/catalog', catalogRouter);
  app.use('/api/alerts', alertsRouter);
  app.use('/api/queries', queriesRouter);
  app.use('/api/users', usersRouter);
  app.use('/api/mandis', mandisRouter);
  app.use('/api/prices', pricesRouter);
  app.use('/api/market', marketplaceRouter);
  app.use('/api/whatsapp', whatsappRouter);

  // The built SPA is served from the gateway when it is present, so the whole
  // product is one origin on one port. Mounted after the API routes so the
  // client-side routing fallback can never shadow /api.
  const frontend = mountFrontend(app);
  if (frontend && config.nodeEnv !== 'test') {
    console.log(`[server] serving frontend from ${frontend}`);
  }

  app.use(notFound);
  app.use(errorHandler);

  return app;
}
