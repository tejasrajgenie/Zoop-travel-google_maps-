import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: "#0b0b18",
        panel: "#12121f",
        "zoop-border": "#1e1e38",
        accent: "#00ADB5",
        "accent-2": "#00d4de",
        "zoop-muted": "#666",
        driving: "#F4A261",
        transit: "#00ADB5",
        walking: "#A8DADC",
        bicycling: "#E9C46A",
        danger: "#ff6b6b",
        success: "#51cf66",
      },
      animation: {
        "spin-fast": "spin 0.6s linear infinite",
      },
    },
  },
  plugins: [],
};

export default config;
