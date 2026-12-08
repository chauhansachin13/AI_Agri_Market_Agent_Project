/**
 * Hindi names for the states and districts the home screen names most often.
 * A place missing here is shown under its English name.
 */
export const PLACE_HI = {
  // States
  'Andhra Pradesh': 'आंध्र प्रदेश',
  Bihar: 'बिहार',
  Gujarat: 'गुजरात',
  Haryana: 'हरियाणा',
  Karnataka: 'कर्नाटक',
  'Madhya Pradesh': 'मध्य प्रदेश',
  Maharashtra: 'महाराष्ट्र',
  Punjab: 'पंजाब',
  Rajasthan: 'राजस्थान',
  'Tamil Nadu': 'तमिलनाडु',
  Telangana: 'तेलंगाना',
  'Uttar Pradesh': 'उत्तर प्रदेश',
  'West Bengal': 'पश्चिम बंगाल',
  // Districts
  Chennai: 'चेन्नई',
  Hanumakonda: 'हनुमकोंडा',
  Hyderabad: 'हैदराबाद',
  Karimnagar: 'करीमनगर',
  Khammam: 'खम्मम',
  Kolkata: 'कोलकाता',
  Nashik: 'नाशिक',
  Patna: 'पटना',
  Pune: 'पुणे',
  Warangal: 'वारंगल',
};

/** A place's Hindi name, else its English one. */
export const placeHi = (name) => (name ? PLACE_HI[name] || name : '');
