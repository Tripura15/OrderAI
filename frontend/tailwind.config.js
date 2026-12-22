/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          900: "#0B1B3A",
          800: "#0F244D",
          700: "#173267",
        },
        brand: {
          50: "#EEF4FF",
          100: "#DCE8FF",
          500: "#2563EB",
          600: "#1D56D8",
          700: "#1744B2",
        },
      },
      boxShadow: {
        card: "0 2px 10px -2px rgba(15, 36, 77, 0.06), 0 1px 3px -1px rgba(15, 36, 77, 0.04)",
      },
    },
  },
  plugins: [],
};
