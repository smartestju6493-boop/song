/** Tailwind build config (UI styles are prebuilt into static/tailwind.css so the app works offline).
 *  Rebuild after changing classes in static/*.html or static/*.js:
 *    npx tailwindcss@3 -c tailwind.config.js -i static/src/tailwind.input.css -o static/tailwind.css --minify
 */
module.exports = {
  darkMode: 'class',
  content: ['./static/**/*.html', './static/**/*.js'],
  theme: {
    extend: {
      colors: {
        studio: { 950: '#0B0F17', 900: '#111827', 800: '#1F2937', 700: '#374151' },
      },
    },
  },
};
