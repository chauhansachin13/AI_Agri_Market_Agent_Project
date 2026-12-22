import { Router } from 'express';

import { asyncRoute } from '../middleware/errorHandler.js';
import { optionalAuth, requireAuth } from '../middleware/auth.js';
import { listQueries, queryStats, saveQuery } from '../store/index.js';
import { fetchLanguages, parseQuery, runAgentQuery } from '../services/aiClient.js';

export const queriesRouter = Router();

function concreteLanguage(code) {
  return code && code !== 'auto' ? code : null;
}

const INTENTS = new Set(['price_query', 'buyer_search', 'sell_advice', 'trend_analysis']);

/**
 * What the previous answer was about, sent back by the client so a follow-up
 * ("should I sell?") can leave the crop and place unsaid. Only these fields
 * pass, as short strings, and only a known intent: the AI service rejects a
 * whole request over one bad field, and it fills gaps with these values, so
 * nothing else may reach it.
 */
function conversationContext(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
  const context = {};
  for (const field of ['crop', 'state', 'district']) {
    const value = raw[field];
    if (typeof value === 'string' && value.trim() && value.length <= 80) {
      context[field] = value.trim();
    }
  }
  if (INTENTS.has(raw.intent)) context.intent = raw.intent;
  return Object.keys(context).length ? context : null;
}

/**
 * Where the farmer farms: the place the client sends (its saved profile,
 * else the app's default), else the signed-in profile's. The AI service uses
 * it only when the question, a pincode and GPS give no place. Short strings
 * only, for the same reason as the conversation context.
 */
function homePlace(...candidates) {
  for (const raw of candidates) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) continue;
    const pick = (value) =>
      typeof value === 'string' && value.trim() && value.length <= 60 ? value.trim() : null;
    const state = pick(raw.state);
    if (state) return { state, district: pick(raw.district) };
  }
  return null;
}

/**
 * Submit a farmer query.
 *
 * The gateway forwards it to the AI service, persists the interaction, and
 * returns the agent response unchanged — the frontend is written against the
 * Section 4.7 schema, so the gateway must not reshape it.
 */
queriesRouter.post(
  '/',
  optionalAuth,
  asyncRoute(async (req, res) => {
    const { query, coordinates, pincode, sessionId, languageOverride, profile: personalisation } =
      req.body || {};

    if (!query || !String(query).trim()) {
      return res.status(400).json({ error: 'Query text is required' });
    }

    const profile = req.user?.location || {};
    const response = await runAgentQuery({
      query: String(query).trim(),
      coordinates: coordinates || null,
      // A pincode saved on the profile is a better default than nothing, but an
      // explicit one in the request always wins.
      pincode: pincode || profile.pincode || null,
      ip_address: req.ip,
      session_id: sessionId || null,
      context: conversationContext(req.body?.context),
      home: homePlace(req.body?.home, profile),
      // An explicit 'auto' means the farmer asked for detection, so the stored
      // profile preference must not quietly override it. A stored 'auto' is
      // the same request, and is never forwarded: the AI service accepts only
      // concrete language codes.
      language_override:
        languageOverride === 'auto'
          ? null
          : languageOverride || concreteLanguage(req.user?.preferredLanguage),
      // Personalisation is supplied per request and forwarded straight through;
      // the gateway does not store it, which is what keeps it local (§6.3).
      profile: personalisation
        ? {
            ...personalisation,
            crops: personalisation.crops ?? req.user?.crops ?? [],
          }
        : null,
    });

    await saveQuery({
      user: req.user?.id,
      sessionId: sessionId || null,
      text: String(query).trim(),
      intent: response.intent,
      // Where the answer was about, which a follow-up may have carried over,
      // falling back to the profile for older AI-service responses.
      entities: {
        crop: response.crop,
        state: response.state || profile.state,
        district: response.district || profile.district,
      },
      englishAnswer: response.english_answer,
      hindiAnswer: response.hindi_answer,
      recommendation: response.prediction?.recommendation,
      confidenceScore: response.confidence_score,
      factCheckStatus: response.fact_check_status,
      reasoningSteps: response.reasoning_steps,
      degraded: response.degraded,
      elapsedMs: response.elapsed_ms,
    });

    return res.json(response);
  }),
);

/** Parse a query without running the agents — used by the frontend for hints. */
queriesRouter.post(
  '/parse',
  asyncRoute(async (req, res) => {
    const { query } = req.body || {};
    if (!query || !String(query).trim()) {
      return res.status(400).json({ error: 'Query text is required' });
    }
    res.json(await parseQuery({ query: String(query).trim() }));
  }),
);

queriesRouter.get(
  '/history',
  requireAuth,
  asyncRoute(async (req, res) => {
    const limit = Math.min(Number.parseInt(req.query.limit, 10) || 20, 100);
    res.json(await listQueries({ userId: req.user.id, limit }));
  }),
);

queriesRouter.get(
  '/stats',
  asyncRoute(async (_req, res) => {
    res.json(await queryStats());
  }),
);

// The language list only changes when the AI service is redeployed, so one
// copy per gateway process is enough. Requests that arrive together share one
// fetch, and a failed fetch is not remembered.
let languages = null;

/** The languages the assistant can answer in (§6.3). */
queriesRouter.get(
  '/languages',
  asyncRoute(async (_req, res) => {
    if (!languages) {
      const pending = fetchLanguages().catch((error) => {
        if (languages === pending) languages = null;
        throw error;
      });
      languages = pending;
    }
    const body = await languages;
    res.set('Cache-Control', 'public, max-age=3600');
    res.json(body);
  }),
);

/** Test hook: forget the cached language list. */
export function resetLanguages() {
  languages = null;
}
