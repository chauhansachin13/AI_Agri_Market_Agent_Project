import { useAuth } from '../context/AuthContext.jsx';

// Where to look when the farmer has not told us: a district in the region
// each language is spoken in.
const PLACE_FOR_LANGUAGE = {
  mr: { state: 'Maharashtra', district: 'Pune' },
  bn: { state: 'West Bengal', district: 'Kolkata' },
  ta: { state: 'Tamil Nadu', district: 'Chennai' },
};
const DEFAULT_PLACE = { state: 'Bihar', district: 'Patna' };

/** The farmer's place from their profile, else their language's region. */
export default function useHomePlace() {
  const { user, language } = useAuth();
  const saved = user?.location;
  if (saved?.state) return { state: saved.state, district: saved.district || null };
  return PLACE_FOR_LANGUAGE[language] || DEFAULT_PLACE;
}
