import './setup-env.js';

import http from 'node:http';

import express from 'express';

import { createApp } from '../src/app.js';
import { resetCatalog } from '../src/routes/catalog.js';
import { resetLanguages } from '../src/routes/queries.js';
import { invalidateCache } from '../src/services/mandiCache.js';
import { resetMarketplace } from '../src/store/marketplace.js';
import { resetAlertStore } from '../src/store/alerts.js';
import { resetMemoryStore } from '../src/store/index.js';

let server;
let baseUrl;
let stubServer;

export async function startTestServer() {
  if (server) return baseUrl;
  const app = createApp();
  await new Promise((resolve) => {
    server = app.listen(0, resolve);
  });
  baseUrl = `http://127.0.0.1:${server.address().port}`;
  return baseUrl;
}

export async function stopTestServer() {
  if (server) {
    await new Promise((resolve) => server.close(resolve));
    server = undefined;
    baseUrl = undefined;
  }
}

/**
 * A stand-in for the Python AI service.
 *
 * The gateway's job is routing, caching, persistence and auth — not inference.
 * Pointing it at a stub that speaks the Section 4.7 schema tests exactly that,
 * without needing the Python service running. `calls` records what the gateway
 * forwarded, so the tests can assert on it. A path added to `failing` answers
 * 503 until it is removed, `delayMs` holds every answer that long, and
 * `prices`, when set, decides what /mandi/prices returns for a query (null
 * for a 500), or gives a promise of it to hold that answer back.
 */
export async function startStubAiService({ failWith } = {}) {
  const calls = [];
  const failing = new Set();
  const stub = { calls, failing, delayMs: 0, prices: null };
  const app = express();
  app.use(express.json());
  app.use(async (req, res, next) => {
    if (stub.delayMs) await new Promise((resolve) => setTimeout(resolve, stub.delayMs));
    if (!failing.has(req.path)) return next();
    calls.push({ path: req.path, query: req.query, failed: true });
    return res.status(503).json({ detail: 'stub unavailable' });
  });

  app.get('/health', (_req, res) => res.json({ status: 'ok', version: 'stub' }));

  app.get('/languages', (_req, res) => {
    calls.push({ path: '/languages' });
    res.json(STUB_LANGUAGES);
  });

  app.post('/agent/query', (req, res) => {
    calls.push({ path: '/agent/query', body: req.body });
    if (failWith) return res.status(failWith).json({ detail: 'stub failure' });
    return res.json({
      intent: 'price_query',
      crop: 'Wheat',
      location: 'Patna, Bihar',
      live_mandi_prices: [
        {
          state: 'Bihar',
          district: 'Patna',
          market: 'Patna City',
          commodity: 'Wheat',
          variety: 'Other',
          grade: 'FAQ',
          arrival_date: '2026-08-01',
          min_price: 2250,
          max_price: 2350,
          modal_price: 2300,
          price_range: 100,
          source: 'agmarknet',
        },
      ],
      buyers: [],
      best_mandi: 'Patna City, Patna',
      trend_analysis: {
        direction: 'stable',
        ema_7: 2300,
        ema_14: 2300,
        ema_30: 2300,
        volatility: 0.01,
        confidence: 0.6,
        samples: 30,
      },
      prediction: { recommendation: 'WAIT', confidence: 0.62, reason: 'prices are flat' },
      confidence_score: 0.78,
      fact_check_status: 'verified',
      fact_check_claims: [],
      english_answer: 'Wheat is Rs 2300 per quintal at Patna City mandi.',
      hindi_answer: 'पटना सिटी मंडी में गेहूं का भाव 2300 रुपये प्रति क्विंटल है।',
      reasoning_steps: ['Intent Detection: price_query', 'Mandi Intelligence: 1 record'],
      retrieved_context: [],
      search_snippets: [],
      elapsed_ms: 42,
      degraded: false,
    });
  });

  app.post('/nlp/parse', (req, res) => {
    calls.push({ path: '/nlp/parse', body: req.body });
    res.json({
      language: 'en',
      intent: 'price_query',
      intent_confidence: 0.8,
      crop: 'Wheat',
      crop_hindi: 'गेहूं',
      quantity_value: null,
      quantity_unit: null,
      location: { state: 'Bihar', district: 'Patna', resolved_by: 'text', confidence: 0.95 },
    });
  });

  app.get('/mandi/prices', async (req, res) => {
    calls.push({ path: '/mandi/prices', query: req.query });
    if (stub.prices) {
      const records = await stub.prices(req.query);
      if (records === null) return res.status(500).json({ detail: 'stub failure' });
      return res.json(records);
    }
    return res.json([
      {
        state: 'Bihar',
        district: 'Patna',
        market: 'Patna City',
        commodity: req.query.crop || 'Wheat',
        variety: 'Other',
        grade: 'FAQ',
        arrival_date: '2026-08-01',
        min_price: 2250,
        max_price: 2350,
        modal_price: 2300,
        price_range: 100,
        source: 'agmarknet',
      },
    ]);
  });

  app.get('/mandi/buyers', (req, res) => {
    calls.push({ path: '/mandi/buyers', query: req.query });
    res.json([
      {
        apmc_name: 'Patna City APMC',
        state: 'Bihar',
        district: 'Patna',
        address: 'Patna City Yard',
        contact: '06123456789',
        trading_hours: '06:00 - 14:00 IST',
        commodities: ['Wheat'],
        source: 'enam',
      },
    ]);
  });

  app.get('/mandi/trend', (req, res) => {
    calls.push({ path: '/mandi/trend', query: req.query });
    res.json({
      direction: 'upward',
      ema_7: 2400,
      ema_14: 2350,
      ema_30: 2300,
      volatility: 0.02,
      confidence: 0.71,
      samples: 45,
    });
  });

  app.get('/catalog', (_req, res) => {
    calls.push({ path: '/catalog' });
    res.json({
      crops: [{ commodity: 'Wheat', group: 'cereal', labels: { en: 'Wheat', hi: 'गेहूं' } }],
      states: [{ name: 'Bihar', labels: { deva: 'बिहार' }, districts: ['Gaya', 'Patna'] }],
    });
  });

  app.get('/mandi/series', (req, res) => {
    calls.push({ path: '/mandi/series', query: req.query });
    res.json({
      crop: req.query.crop,
      state: req.query.state ?? null,
      district: req.query.district ?? null,
      points: [
        { date: '2026-07-30', modal_price: 2280 },
        { date: '2026-07-31', modal_price: 2290 },
        { date: '2026-08-01', modal_price: 2300 },
      ],
    });
  });

  app.get('/weather/outlook', (req, res) => {
    calls.push({ path: '/weather/outlook', query: req.query });
    res.json({
      state: req.query.state ?? null,
      district: req.query.district ?? null,
      source: 'climatology',
      live: false,
      days: [{ day: '2026-08-01', rainfall_mm: 0, max_temp_c: 31, min_temp_c: 22 }],
    });
  });

  await new Promise((resolve) => {
    stubServer = app.listen(0, resolve);
  });

  process.env.AI_SERVICE_URL = `http://127.0.0.1:${stubServer.address().port}`;
  stub.url = process.env.AI_SERVICE_URL;
  return stub;
}

/** What the stub's /languages answers, in the AI service's shape. */
export const STUB_LANGUAGES = {
  languages: [
    {
      code: 'hi',
      name: 'हिन्दी',
      english_name: 'Hindi',
      script: 'Devanagari',
      speech_tag: 'hi-IN',
      has_templates: true,
    },
    {
      code: 'en',
      name: 'English',
      english_name: 'English',
      script: 'Latin',
      speech_tag: 'en-IN',
      has_templates: true,
    },
  ],
  default: 'hi',
  neural_translation: false,
};

export async function stopStubAiService() {
  if (stubServer) {
    await new Promise((resolve) => stubServer.close(resolve));
    stubServer = undefined;
  }
}

export function resetStore() {
  resetMemoryStore();
  resetAlertStore();
  resetMarketplace();
  invalidateCache();
  resetCatalog();
  resetLanguages();
}

export async function api(path, { method = 'GET', body, token } = {}) {
  const headers = {};
  if (body) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${baseUrl}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  const text = await response.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  return { status: response.status, headers: response.headers, data };
}

/**
 * A request exactly as given: the path is not normalised, no Accept-Encoding
 * is added and the body is returned undecoded, which fetch would not allow.
 */
export function raw(path, { method = 'GET', headers = {} } = {}) {
  const { hostname, port } = new URL(baseUrl);
  return new Promise((resolve, reject) => {
    const request = http.request({ hostname, port, path, method, headers }, (response) => {
      const chunks = [];
      response.on('data', (chunk) => chunks.push(chunk));
      response.on('end', () =>
        resolve({
          status: response.statusCode,
          headers: response.headers,
          body: Buffer.concat(chunks),
        }),
      );
    });
    request.on('error', reject);
    request.end();
  });
}

export const validFarmer = {
  name: 'Ramesh Kumar',
  phone: '9876543210',
  password: 'mandi123',
  preferredLanguage: 'hi',
  location: { state: 'Bihar', district: 'Patna', pincode: '800001' },
  crops: ['Wheat', 'Potato'],
};

export async function registerFarmer(overrides = {}) {
  const { data } = await api('/api/auth/register', {
    method: 'POST',
    body: { ...validFarmer, ...overrides },
  });
  return data;
}
