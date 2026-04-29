/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        surface: {
          900: "#0f1117",
          800: "#1a1d2e",
          700: "#252940",
          600: "#2f3452",
        },
        accent: {
          buy: "#22c55e",
          sell: "#ef4444",
          sl: "#f97316",
          tp: "#3b82f6",
        },
      },
    },
  },
  plugins: [],
};
