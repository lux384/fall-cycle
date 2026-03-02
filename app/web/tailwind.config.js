/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        planetary: '#334EAC',
        universe: '#7096D1',
        milkyway: '#FFF9F0',
        venus: '#BAD6EB',
        meteor: '#EDF0F5',
        galaxy: '#081F5C',
        sky: '#D0E3FF',
      },
      fontFamily: {
        sans: ['Poppins', 'sans-serif'],
        body: ['Poppins', 'sans-serif'],
        display: ['Poppins', 'sans-serif'],
        poppins: ['Poppins', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
