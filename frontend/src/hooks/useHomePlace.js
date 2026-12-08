import { useAuth } from '../context/AuthContext.jsx';

// Where to look when the farmer has not told us: a district in the region
// each language is spoken in, else Warangal.
const PLACE_FOR_LANGUAGE = {
  mr: { state: 'Maharashtra', district: 'Pune' },
  bn: { state: 'West Bengal', district: 'Kolkata' },
  ta: { state: 'Tamil Nadu', district: 'Chennai' },
};
export const DEFAULT_PLACE = { state: 'Telangana', district: 'Warangal' };

/** The farmer's place from their profile, else their language's region, else Warangal. */
export default function useHomePlace() {
  const { user, language } = useAuth();
  const saved = user?.location;
  if (saved?.state) return { state: saved.state, district: saved.district || null };
  return PLACE_FOR_LANGUAGE[language] || DEFAULT_PLACE;
}
