/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        // Original SalesPulse scientific palette: deep indigo-violet, royal violet, cyan-teal & slate
        navy: {
          50: "#f4f1fa",
          100: "#e6dff4",
          700: "#4b2e83",
          800: "#392266",
          900: "#281748",
          950: "#190d30",
        },
        teal: {
          50: "#ecfeff",
          100: "#cffafe",
          500: "#06b6d4",
          600: "#0891b2",
          700: "#0e7490",
        },
      },
    },
  },
  plugins: [],
};
