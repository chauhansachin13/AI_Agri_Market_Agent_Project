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
        // Near-black with a green cast rather than pure grey, so dark mode
        // still reads as part of the same product.
        soil: {
          50: '#f7f8f7',
          100: '#eceeec',
          200: '#d5dad6',
          300: '#b0b9b2',
          400: '#849289',
          500: '#65746b',
          600: '#4f5c55',
          700: '#414b46',
          800: '#1a201d',
          900: '#0f1411',
          950: '#080b09',
        },
      },
      fontFamily: {
        // Noto Sans Devanagari keeps Hindi legible at small sizes on Android,
        // where the default fallback is often poorly hinted.
        sans: [
          'Inter var', 'Inter', '-apple-system', 'BlinkMacSystemFont',
          'Noto Sans Devanagari', 'Noto Sans Bengali', 'Noto Sans Tamil',
          'system-ui', 'sans-serif',
        ],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      borderRadius: {
        '4xl': '2rem',
      },
      boxShadow: {
        card: '0 1px 2px rgb(16 24 20 / 0.04), 0 8px 24px -12px rgb(16 24 20 / 0.12)',
        lift: '0 2px 4px rgb(16 24 20 / 0.05), 0 20px 44px -20px rgb(16 24 20 / 0.22)',
        glow: '0 0 0 1px rgb(34 197 94 / 0.16), 0 12px 36px -12px rgb(34 197 94 / 0.34)',
      },
      keyframes: {
        'fade-up': {
          from: { opacity: '0', transform: 'translateY(12px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '100%': { transform: 'translateX(100%)' },
        },
        'pulse-ring': {
          '0%': { transform: 'scale(0.9)', opacity: '0.7' },
          '70%': { transform: 'scale(1.6)', opacity: '0' },
          '100%': { opacity: '0' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-8px)' },
        },
        // --- the farm scene and the rest of the motion system --------------
        // Every one of these rests on a visible state: an animation that never
        // runs (reduced motion, a throttled tab) leaves the page readable.
        'pop-in': {
          from: { opacity: '0', transform: 'translateY(10px) scale(0.96)' },
          to: { opacity: '1', transform: 'translateY(0) scale(1)' },
        },
        'page-in': {
          from: { opacity: '0', transform: 'translateY(14px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        sway: {
          '0%, 100%': { transform: 'rotate(-2.5deg)' },
          '50%': { transform: 'rotate(2.5deg)' },
        },
        drift: {
          from: { transform: 'translateX(-30vw)' },
          to: { transform: 'translateX(130vw)' },
        },
        twinkle: {
          '0%, 100%': { opacity: '0.9' },
          '50%': { opacity: '0.25' },
        },
        firefly: {
          '0%, 100%': { transform: 'translate(0, 0)', opacity: '0.9' },
          '25%': { transform: 'translate(14px, -10px)', opacity: '0.35' },
          '50%': { transform: 'translate(4px, -22px)', opacity: '1' },
          '75%': { transform: 'translate(-12px, -8px)', opacity: '0.4' },
        },
        'crop-bounce': {
          '0%, 80%, 100%': { transform: 'translateY(0) scale(1)' },
          '40%': { transform: 'translateY(-7px) scale(1.12)' },
        },
        marquee: {
          from: { transform: 'translateX(0)' },
          to: { transform: 'translateX(-50%)' },
        },
        shine: {
          from: { transform: 'translateX(-120%) skewX(-18deg)' },
          to: { transform: 'translateX(220%) skewX(-18deg)' },
        },
        'spin-slow': {
          to: { transform: 'rotate(360deg)' },
        },
        burst: {
          '0%': { transform: 'translate(0, 0) scale(0.4)', opacity: '0' },
          '20%': { opacity: '1' },
          '100%': { transform: 'translate(var(--bx), var(--by)) scale(1)', opacity: '0' },
        },
        drive: {
          from: { transform: 'translateX(-8rem)' },
          to: { transform: 'translateX(calc(100vw + 8rem))' },
        },
        bump: {
          '0%, 100%': { transform: 'translateY(0) rotate(0deg)' },
          '30%': { transform: 'translateY(-2px) rotate(-1.5deg)' },
          '60%': { transform: 'translateY(0.5px) rotate(1deg)' },
        },
        rise: {
          '0%': { transform: 'translateY(0) rotate(0deg)', opacity: '0' },
          '15%': { opacity: '0.9' },
          '100%': { transform: 'translateY(-220px) rotate(25deg)', opacity: '0' },
        },
        'gradient-pan': {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
        rain: {
          from: { transform: 'translateY(-6px)', opacity: '0' },
          '30%': { opacity: '1' },
          to: { transform: 'translateY(12px)', opacity: '0' },
        },
        wiggle: {
          '0%, 100%': { transform: 'rotate(0deg)' },
          '25%': { transform: 'rotate(-10deg)' },
          '75%': { transform: 'rotate(10deg)' },
        },
        'flip-glass': {
          '0%, 40%': { transform: 'rotate(0deg)' },
          '50%, 90%': { transform: 'rotate(180deg)' },
          '100%': { transform: 'rotate(360deg)' },
        },
        grow: {
          from: { transform: 'scaleY(0)' },
          to: { transform: 'scaleY(1)' },
        },
      },
      animation: {
        // No fill mode: the resting state is visible, so if the animation never
        // runs the content is simply there.
        'fade-up': 'fade-up 0.5s cubic-bezier(0.22, 1, 0.36, 1)',
        shimmer: 'shimmer 1.8s infinite',
        'pulse-ring': 'pulse-ring 2s cubic-bezier(0.24, 0, 0.38, 1) infinite',
        float: 'float 6s ease-in-out infinite',
        'pop-in': 'pop-in 0.42s cubic-bezier(0.22, 1.2, 0.36, 1) both',
        'page-in': 'page-in 0.45s cubic-bezier(0.22, 1, 0.36, 1)',
        sway: 'sway 4.5s ease-in-out infinite',
        drift: 'drift 90s linear infinite',
        twinkle: 'twinkle 3.2s ease-in-out infinite',
        firefly: 'firefly 7s ease-in-out infinite',
        'crop-bounce': 'crop-bounce 1.2s ease-in-out infinite',
        marquee: 'marquee 45s linear infinite',
        shine: 'shine 2.6s ease-in-out infinite',
        'spin-slow': 'spin-slow 40s linear infinite',
        burst: 'burst 0.9s cubic-bezier(0.22, 1, 0.36, 1) both',
        drive: 'drive 38s linear infinite',
        bump: 'bump 0.7s ease-in-out infinite',
        rise: 'rise 9s ease-in infinite',
        'gradient-pan': 'gradient-pan 8s ease-in-out infinite',
        rain: 'rain 1.1s linear infinite',
        wiggle: 'wiggle 0.5s ease-in-out',
        'flip-glass': 'flip-glass 3s ease-in-out infinite',
        grow: 'grow 1.2s cubic-bezier(0.22, 1, 0.36, 1)',
      },
      transitionTimingFunction: {
        smooth: 'cubic-bezier(0.22, 1, 0.36, 1)',
      },
    },
  },
  plugins: [],
};
