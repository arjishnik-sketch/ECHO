/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#050811",
        surface: "#0a0f1d",
        "surface-elevated": "#111827",
        "surface-highlight": "#172033",
        border: "#162032",
        "border-light": "#23324c",
        // Primary Electric Cyan for navigation, active items & focus
        primary: {
          DEFAULT: "#38bdf8",
          hover: "#7dd3fc",
          subtle: "rgba(56, 189, 248, 0.12)",
        },
        // Electric Teal for live verified market data
        teal: {
          DEFAULT: "#14b8a6",
          hover: "#2dd4bf",
          glow: "rgba(20, 184, 166, 0.15)",
        },
        // Price Movement: Emerald for positive gains
        emerald: {
          DEFAULT: "#10b981",
          light: "#34d399",
          glow: "rgba(16, 185, 129, 0.15)",
        },
        // Price Movement: Muted Coral for negative losses
        coral: {
          DEFAULT: "#f43f5e",
          dark: "#e11d48",
          glow: "rgba(244, 63, 94, 0.15)",
        },
        warning: "#f59e0b",
      },
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          "'Segoe UI'",
          "Roboto",
          "Helvetica",
          "Arial",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "'Liberation Mono'",
          "'Courier New'",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};
