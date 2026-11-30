import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { 50: "#f0fdfa", 100: "#ccfbf1", 200: "#99f6e4", 300: "#5eead4", 400: "#2dd4bf", 500: "#14b8a6", 600: "#0d9488", 700: "#0f766e", 800: "#115e59" },
        navy: { 50: "#f5f7fb", 100: "#e8ecf4", 200: "#d3dae8", 300: "#aab6cf", 400: "#7886a6", 500: "#55648a", 600: "#3b4a70", 700: "#2a3858", 800: "#1b2745", 900: "#0f1a33" },
      },
      boxShadow: { soft: "0 1px 2px rgba(15,26,51,.04), 0 10px 28px -14px rgba(15,26,51,.14)" },
    },
  },
  plugins: [],
};
export default config;