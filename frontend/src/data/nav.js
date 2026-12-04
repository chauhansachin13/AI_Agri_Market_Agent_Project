// Every place in the app, in the order it is shown: in the phone menu, and in
// the sidebar on a wide screen. `secondary` places sit below a divider there.
export const LINKS = [
  { to: '/', icon: 'home', label: 'Home', hi: 'होम', end: true },
  { to: '/chat', icon: 'chat', label: 'Ask', hi: 'पूछें' },
  { to: '/dashboard', icon: 'prices', label: 'Mandi prices', hi: 'मंडी भाव' },
  { to: '/prices', icon: 'trend', label: 'Trends', hi: 'भाव का रुझान' },
  { to: '/market', icon: 'store', label: 'Market', hi: 'बाज़ार' },
  { to: '/alerts', icon: 'bell', label: 'Alerts', hi: 'भाव अलर्ट' },
  { to: '/accuracy', icon: 'target', label: 'Accuracy', hi: 'सटीकता', secondary: true },
];

// What each page is called, for the bar at the top: Hindi on a phone, where
// the bar is the app's own, and both languages on a wide screen.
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
