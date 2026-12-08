import { useEffect, useState } from 'react';

import * as api from '../services/api.js';

// Shown until the catalog arrives, and kept if it cannot be fetched (offline,
// or the AI service is down): the pickers must never render empty.
export const FALLBACK_CATALOG = {
  crops: [
    ['Wheat', 'cereal', 'गेहूं'],
    ['Paddy(Dhan)(Common)', 'cereal', 'धान'],
    ['Rice', 'cereal', 'चावल'],
    ['Maize', 'cereal', 'मक्का'],
    ['Mustard', 'oilseed', 'सरसों'],
    ['Soyabean', 'oilseed', 'सोयाबीन'],
    ['Potato', 'vegetable', 'आलू'],
    ['Onion', 'vegetable', 'प्याज'],
    ['Tomato', 'vegetable', 'टमाटर'],
  ].map(([commodity, group, hi]) => ({
    commodity,
    group,
    labels: { en: commodity.split('(')[0].trim(), hi },
  })),
  states: [
    ['Telangana', ['Warangal', 'Hyderabad', 'Karimnagar', 'Khammam', 'Nizamabad']],
    ['Bihar', ['Patna', 'Muzaffarpur', 'Gaya', 'Bhagalpur', 'Nalanda']],
    ['Madhya Pradesh', ['Indore', 'Bhopal', 'Ujjain', 'Jabalpur']],
    ['Maharashtra', ['Nashik', 'Pune', 'Solapur', 'Nagpur']],
    ['Punjab', ['Ludhiana', 'Amritsar', 'Jalandhar']],
    ['Uttar Pradesh', ['Lucknow', 'Kanpur', 'Varanasi', 'Agra']],
  ].map(([name, districts]) => ({ name, labels: {}, districts })),
};

let pending = null;
let loaded = null;

function fetchCatalog() {
  if (!pending) {
    pending = api
      .catalog()
      .then((catalog) => {
        loaded = catalog;
        return catalog;
      })
      .catch(() => {
        pending = null; // try again on the next mount
        return null;
      });
  }
  return pending;
}

/** The crops and places the assistant understands, fetched once per page load. */
export default function useCatalog() {
  const [catalog, setCatalog] = useState(loaded || FALLBACK_CATALOG);

  useEffect(() => {
    if (loaded) return undefined;
    let active = true;
    fetchCatalog().then((result) => {
      if (active && result) setCatalog(result);
    });
    return () => {
      active = false;
    };
  }, []);

  return catalog;
}

/** Test hook: forget the fetched catalog. */
export function resetCatalogCache() {
  pending = null;
  loaded = null;
}
