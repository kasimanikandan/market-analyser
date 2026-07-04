import type { Config } from 'tailwindcss'

const config: Config = {
  darkMode: ['class'],
  content: ['./src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        background: '#0F172A',
        surface: '#1E293B',
        border: '#334155',
        primary: { DEFAULT: '#0EA5E9', foreground: '#FFFFFF' },
        success: '#22C55E',
        danger: '#EF4444',
        warning: '#F59E0B',
        'text-primary': '#F1F5F9',
        'text-muted': '#94A3B8',
      },
      fontFamily: { sans: ['Inter', 'system-ui', 'sans-serif'] },
      keyframes: {
        slide: {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(400%)' },
        },
      },
      animation: {
        slide: 'slide 1.5s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}

export default config
