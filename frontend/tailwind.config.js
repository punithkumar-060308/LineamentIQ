/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', '"Noto Sans Gujarati"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      colors: {
        abyss: "#050a14",
        atlas: "#0b1426",
        tealpulse: "#14b8a6",
        amberwarn: "#f59e0b",
        crimsonrisk: "#ef4444",
      },
    },
  },
  plugins: [],
};
