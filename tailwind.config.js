/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './index.html',
    './data/*.js',
    './sections/**/*.html',
    './masail/**/*.html',
    './terms/**/*.html'
  ],
  safelist: [
    'hidden',
    'block',
    'inline-flex',
    'flex',
    'grid',
    'opacity-40',
    'opacity-70',
    'cursor-wait',
    'cursor-pointer',
    'dark:text-amber-200'
  ],
  theme: {
    extend: {}
  },
  plugins: []
};
