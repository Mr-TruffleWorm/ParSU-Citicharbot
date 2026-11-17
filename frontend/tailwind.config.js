/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        navy: '#042247',
        gold: '#fec008',
        tint: '#E3EAF4',
        white: '#FFFFFF',
      },
      fontFamily: {
        sans: ['"Public Sans"', 'system-ui', 'sans-serif'],
      },
      maxWidth: {
        design: '1280px',
        chat: '768px',
      },
      width: {
        sidebar: '320px',
        rail: '88px',
      },
      height: {
        topnav: '56px',
        input: '56px',
      },
    },
  },
  plugins: [],
}
