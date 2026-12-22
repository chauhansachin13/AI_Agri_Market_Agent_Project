import axios from 'axios';

const client = axios.create({
  baseURL: import.meta.env?.VITE_API_URL || '/api',
  timeout: 40000,
  headers: { 'Content-Type': 'application/json' },
});

const TOKEN_KEY = 'agri.token';

export const tokenStore = {
  get: () => {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null; // private browsing, or storage disabled
    }
  },
  set: (token) => {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* non-fatal: the session simply will not survive a reload */
    }
  },
};

client.interceptors.request.use((request) => {
  const token = tokenStore.get();
  if (token) request.headers.Authorization = `Bearer ${token}`;
  return request;
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    // Surface the server's message rather than axios's generic status text.
    const message =
      error.response?.data?.error || error.response?.data?.detail || error.message;
    if (error.response?.status === 401) tokenStore.set(null);
    return Promise.reject(new Error(message));
  },
);

// --- auth -------------------------------------------------------------------
export const register = (payload) => client.post('/auth/register', payload).then((r) => r.data);
export const login = (payload) => client.post('/auth/login', payload).then((r) => r.data);
export const me = () => client.get('/auth/me').then((r) => r.data);

// --- queries ----------------------------------------------------------------
export const askAgent = (payload) => client.post('/queries', payload).then((r) => r.data);
export const parseQuery = (query) => client.post('/queries/parse', { query }).then((r) => r.data);
export const queryHistory = (limit = 20) =>
  client.get('/queries/history', { params: { limit } }).then((r) => r.data);

// --- catalog ----------------------------------------------------------------
export const catalog = () => client.get('/catalog').then((r) => r.data);

// When the network is slow or failing, the service worker answers with the
// last good copy and marks it (public/sw.js). Such figures may be days old, so
// the answers the home screen shows as today's say so with `fromCache: true`.
const markCopy = (response) =>
  response.headers.get('x-from-cache') === 'true'
    ? { ...response.data, fromCache: true }
    : response.data;

// --- market data ------------------------------------------------------------
export const mandiPrices = (params) => client.get('/mandis', { params }).then((r) => r.data);
// Today's best rate for each staple crop, picked by the gateway in one call:
// { state, district, rows: [{ commodity, price, market, district, live }] }.
// The gateway sends no-store when some crops were missing or late: such an
// answer is shown but marked `partial`, so it is not kept for the tab.
export const todayRates = ({ state, district }) =>
  client
    .get('/mandis/today', { params: { state, district: district || undefined } })
    .then((response) =>
      /no-store/i.test(response.headers.get('cache-control') || '')
        ? { ...markCopy(response), partial: true }
        : markCopy(response),
    );
export const mandiBuyers = (params) => client.get('/mandis/buyers', { params }).then((r) => r.data);
export const priceTrend = (params) => client.get('/prices/trend', { params }).then((r) => r.data);
export const priceSeries = (params) => client.get('/prices/series', { params }).then((r) => r.data);

// --- forecasting and weather (§6.3) -----------------------------------------
export const priceForecast = (params) =>
  client.get('/prices/forecast', { params }).then((r) => r.data);
export const weatherOutlook = (params) =>
  client.get('/prices/weather', { params }).then(markCopy);

// Every language picker on screen (the phone's bar, the wide screen's bar, the
// menu) asks for this list, so they share one request per page load. A failed
// request is not kept, so a picker opened later can try again.
let languagesRequest = null;
export function supportedLanguages() {
  if (!languagesRequest) {
    languagesRequest = client.get('/queries/languages').then((r) => r.data);
    languagesRequest.catch(() => {
      languagesRequest = null;
    });
  }
  return languagesRequest;
}

// --- marketplace (§6.3) ------------------------------------------------------
export const listListings = (params) =>
  client.get('/market/listings', { params }).then((r) => r.data);
export const getListing = (id) => client.get(`/market/listings/${id}`).then((r) => r.data);
export const createListing = (payload) =>
  client.post('/market/listings', payload).then((r) => r.data);
export const updateListing = (id, payload) =>
  client.patch(`/market/listings/${id}`, payload).then((r) => r.data);
export const makeOffer = (id, payload) =>
  client.post(`/market/listings/${id}/offers`, payload).then((r) => r.data);
export const acceptOffer = (id) =>
  client.post(`/market/offers/${id}/accept`).then((r) => r.data);
export const rejectOffer = (id) =>
  client.post(`/market/offers/${id}/reject`).then((r) => r.data);
export const withdrawOffer = (id) =>
  client.post(`/market/offers/${id}/withdraw`).then((r) => r.data);
export const myOffers = () => client.get('/market/offers/mine').then((r) => r.data);

// --- price alerts -----------------------------------------------------------
export const listAlerts = (status) =>
  client.get('/alerts', { params: status ? { status } : {} }).then((r) => r.data);
export const createAlert = (payload) => client.post('/alerts', payload).then((r) => r.data);
export const checkAlerts = () => client.post('/alerts/check').then((r) => r.data);
export const updateAlert = (id, payload) =>
  client.patch(`/alerts/${id}`, payload).then((r) => r.data);
export const deleteAlert = (id) => client.delete(`/alerts/${id}`).then((r) => r.data);

// --- profile ----------------------------------------------------------------
export const updateProfile = (payload) =>
  client.patch('/users/profile', payload).then((r) => r.data);

export default client;
