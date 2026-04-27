/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Semantic tokens mapped to CSS variables
        'bg': 'var(--bg)',
        'bg-secondary': 'var(--bg-secondary)',
        'bg-card': 'var(--bg-card)',
        'accent-cyan': 'var(--accent-cyan)',
        'accent-violet': 'var(--accent-violet)',
        'accent-cyan-dim': 'var(--accent-cyan-dim)',
        'accent-violet-dim': 'var(--accent-violet-dim)',
        'text-primary': 'var(--text-primary)',
        'text-secondary': 'var(--text-secondary)',
        'text-muted': 'var(--text-muted)',
        'border-glass': 'var(--border-glass)',
        'border-glow': 'var(--border-glow)',
        // Semantic action colors
        'action-phase': 'var(--action-phase)',
        'action-tool': 'var(--action-tool)',
        'action-success': 'var(--action-success)',
        'action-error': 'var(--action-error)',
        // Semantic status colors
        'status-green': 'var(--status-green)',
        'status-red': 'var(--status-red)',
        'status-yellow': 'var(--status-yellow)',
        'status-blue': 'var(--status-blue)',
        'status-orange': 'var(--status-orange)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Menlo', 'monospace'],
      },
      backdropBlur: {
        glass: '20px',
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow': 'glow 2s ease-in-out infinite alternate',
      },
      keyframes: {
        glow: {
          '0%': { boxShadow: '0 0 5px rgba(0, 212, 255, 0.2)' },
          '100%': { boxShadow: '0 0 20px rgba(0, 212, 255, 0.4)' },
        },
      },
    },
  },
  plugins: [],
}
