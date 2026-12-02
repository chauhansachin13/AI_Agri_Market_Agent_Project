/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Agricultural green, tuned so the 600/700 steps stay legible as text
        // on both the light wash and the dark surface.
        mandi: {
          50: '#f0fdf4',
          100: '#dcfce7',
          200: '#bbf7d0',
          300: '#86efac',
          400: '#4ade80',
          500: '#22c55e',
          600: '#16a34a',
          700: '#15803d',
          800: '#166534',
          900: '#14532d',
          950: '#052e16',
        },
        // Warm earth tone for accents, so the palette is not monochrome green.
        harvest: {
          100: '#fef3c7',
          300: '#fcd34d',
          500: '#f59e0b',
          600: '#d97706',
          700: '#b45309',
        },
        // Cool, slightly blue greys: the neutral of a plain, well-made Android
        // app, rather than tinted "brand" greys.
        soil: {
          50: '#f6f8fa',
          100: '#eef1f5',
          200: '#dfe5ec',
          300: '#c3ccd7',
          400: '#93a1b1',
          500: '#67768a',
          600: '#4d5b6e',
          700: '#3a4657',
          800: '#1b2533',
          900: '#121a26',
          950: '#0b111b',
        },
        // The app's chrome: top bar, bottom bar, buttons, the user's bubbles.
        navy: {
          50: '#eef3f9',
          100: '#d9e3f0',
          200: '#b6c8df',
          300: '#8aa6c8',
          400: '#5d82ad',
          500: '#3d6491',
          600: '#2c4d75',
          700: '#1e3a5f',
          800: '#172e4c',
          900: '#12233a',
          950: '#0b1626',
        },
      },
      fontFamily: {
        // Noto Sans Devanagari keeps Hindi legible at small sizes on Android,
        // where the default fallback is often poorly hinted.
        // The phone's own font (Roboto on Android): no download, and the app
        // reads like the rest of the phone.
        sans: [
          'system-ui', 'Roboto', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI',
          'Noto Sans Devanagari', 'Noto Sans Bengali', 'Noto Sans Tamil', 'sans-serif',
        ],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      borderRadius: {
        '4xl': '2rem',
      },
      boxShadow: {
        card: '0 1px 2px rgb(18 26 38 / 0.06)',
        lift: '0 4px 12px rgb(18 26 38 / 0.10)',
      },
      // Motion as Android's Material 3 does it: short, purposeful, and on
      // transform and opacity only, so the compositor runs it off the main
      // thread. Every keyframe ends on the element's resting state.
      keyframes: {
        // The ring around the mic while it is listening, as Android draws it.
        'pulse-ring': {
          '0%': { transform: 'scale(0.9)', opacity: '0.7' },
          '70%': { transform: 'scale(1.5)', opacity: '0' },
          '100%': { opacity: '0' },
        },
        'rise-in': { from: { opacity: '0', transform: 'translateY(12px)' } },
        'page-enter': { from: { opacity: '0', transform: 'translateY(10px)' } },
        'slide-in-right': { from: { opacity: '0', transform: 'translateX(16px)' } },
        'pop-in': { from: { opacity: '0', transform: 'scale(0.85)' } },
        'pill-in': { from: { opacity: '0.3', transform: 'scaleX(0.45)' } },
        'bar-fill': { from: { transform: 'scaleX(0)' } },
        typing: {
          '0%, 60%, 100%': { transform: 'translateY(0)', opacity: '0.45' },
          '30%': { transform: 'translateY(-4px)', opacity: '1' },
        },
        'spin-in': { from: { opacity: '0', transform: 'rotate(-90deg) scale(0.6)' } },
        'slow-spin': { to: { transform: 'rotate(360deg)' } },
        drift: { from: { transform: 'translateX(-10px)' }, to: { transform: 'translateX(10px)' } },
        rain: {
          from: { transform: 'translateY(-14px)', opacity: '0' },
          '25%': { opacity: '0.9' },
          to: { transform: 'translateY(46px)', opacity: '0' },
        },
        'sun-rise': { from: { opacity: '0', transform: 'translateY(16px)' } },
      },
      animation: {
        'pulse-ring': 'pulse-ring 1.6s cubic-bezier(0.24, 0, 0.38, 1) infinite',
        // `backwards` holds the start frame through a stagger delay.
        'rise-in': 'rise-in 0.45s cubic-bezier(0.05, 0.7, 0.1, 1) backwards',
        'page-enter': 'page-enter 0.32s cubic-bezier(0.05, 0.7, 0.1, 1)',
        'slide-in-right': 'slide-in-right 0.34s cubic-bezier(0.05, 0.7, 0.1, 1)',
        'pop-in': 'pop-in 0.32s cubic-bezier(0.34, 1.4, 0.64, 1) backwards',
        'pill-in': 'pill-in 0.36s cubic-bezier(0.05, 0.7, 0.1, 1)',
        'bar-fill': 'bar-fill 0.8s cubic-bezier(0.2, 0, 0, 1)',
        typing: 'typing 1.2s ease-in-out infinite',
        'spin-in': 'spin-in 0.4s cubic-bezier(0.05, 0.7, 0.1, 1)',
        'slow-spin': 'slow-spin 48s linear infinite',
        drift: 'drift 7s ease-in-out infinite alternate',
        rain: 'rain 1.1s linear infinite',
        'sun-rise': 'sun-rise 0.9s cubic-bezier(0.05, 0.7, 0.1, 1)',
      },
      transitionTimingFunction: {
        smooth: 'cubic-bezier(0.22, 1, 0.36, 1)',
        emphasized: 'cubic-bezier(0.05, 0.7, 0.1, 1)',
      },
    },
  },
  plugins: [],
};
