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
        midnight: {
          950: "#05091A",
          900: "#0B122E",
          800: "#121C42",
          700: "#1B285A",
        },
        electric: {
          400: "#A855F7",
          500: "#9333EA",
          600: "#7E22CE",
        },
      },
    },
  },
  plugins: [],
};

export default config;
