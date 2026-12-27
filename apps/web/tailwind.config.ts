import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        abyss: "#101820",
        slateSteel: "#354B60",
        accentSteel: "#7394AC",
        mistIce: "#B8D0DE",
        frost: "#F0F5F7",
        statusConfirmed: "#E11D48",
        statusLikelyFp: "#0D9488",
        statusNeedsReview: "#D97706",
        statusUnreproducible: "#7394AC",
      },
      fontFamily: {
        sans: [
          "Helvetica Neue",
          "var(--font-inter)",
          "Inter",
          "-apple-system",
          "BlinkMacSystemFont",
          "sans-serif",
        ],
        mono: [
          "var(--font-jetbrains-mono)",
          "JetBrains Mono",
          "ui-monospace",
          "SFMono-Regular",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};

export default config;
