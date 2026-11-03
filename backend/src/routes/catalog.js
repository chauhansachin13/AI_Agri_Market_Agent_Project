import { Router } from 'express';

import { asyncRoute } from '../middleware/errorHandler.js';
import { fetchCatalog } from '../services/aiClient.js';

export const catalogRouter = Router();

// The catalog only changes when the AI service is redeployed, so one copy per
// gateway process is enough; a failed fetch is not remembered.
let catalog = null;

/** Every crop and place the assistant understands, for the pickers. */
catalogRouter.get(
  '/',
  asyncRoute(async (_req, res) => {
    catalog = catalog || (await fetchCatalog());
    res.set('Cache-Control', 'public, max-age=3600');
    res.json(catalog);
  }),
);

/** Test hook: forget the cached catalog. */
export function resetCatalog() {
  catalog = null;
}
