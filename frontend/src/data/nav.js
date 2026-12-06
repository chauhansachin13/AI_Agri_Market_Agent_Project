/**
 * Every place in the app, in the order it is shown. The phone's menu, the
 * laptop's rail and the wide screen's drawer all read this one list, so a new
 * page is added once. `short` labels fit under an icon on the rail.
 */
export const LINKS = [
  { to: '/', icon: 'home', label: 'Home', hi: 'होम', end: true },
  { to: '/chat', icon: 'chat', label: 'Ask', hi: 'पूछें' },
  { to: '/dashboard', icon: 'prices', label: 'Mandi prices', short: 'Prices', hi: 'मंडी भाव', shortHi: 'भाव' },
  { to: '/prices', icon: 'trend', label: 'Trends', hi: 'भाव का रुझान', shortHi: 'रुझान' },
  { to: '/market', icon: 'store', label: 'Market', hi: 'बाज़ार' },
  { to: '/alerts', icon: 'bell', label: 'Alerts', hi: 'भाव अलर्ट', shortHi: 'अलर्ट' },
  { to: '/accuracy', icon: 'target', label: 'Accuracy', hi: 'सटीकता', secondary: true },
];

// What the bar at the top calls each page.
export const TITLES = {
  '/': { en: 'Home', hi: 'होम' },
  '/chat': { en: 'Ask', hi: 'मंडी सहायक' },
  '/dashboard': { en: 'Mandi prices', hi: 'मंडी भाव' },
  '/prices': { en: 'Trends', hi: 'भाव का रुझान' },
  '/market': { en: 'Market', hi: 'बाज़ार' },
  '/alerts': { en: 'Price alerts', hi: 'भाव अलर्ट' },
  '/accuracy': { en: 'Accuracy', hi: 'सटीकता' },
  '/login': { en: 'Sign in', hi: 'लॉगिन' },
  '/profile': { en: 'Profile', hi: 'प्रोफ़ाइल' },
};
