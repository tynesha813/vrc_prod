/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50:  '#eeedfe',
          100: '#cecbf6',
          500: '#7f77dd',
          700: '#534ab7',
          900: '#26215c',
        }
      }
    }
  },
  plugins: [],
}
