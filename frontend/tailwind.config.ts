import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#070403",
        slate: "#d2b39b",
        panel: "rgba(22, 11, 7, 0.72)",
        stroke: "rgba(255, 140, 66, 0.18)",
        aurora: {
          blue: "#FF944D",
          cyan: "#FFB366",
          purple: "#C95F22",
          rose: "#FF6A2A",
          amber: "#FFC170",
        },
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(255,255,255,0.06), 0 22px 90px rgba(255, 106, 42, 0.2)",
        focus: "0 0 0 1px rgba(255, 179, 102, 0.42), 0 0 34px rgba(255, 106, 42, 0.24)",
      },
      backgroundImage: {
        "hero-radial":
          "radial-gradient(circle at top, rgba(255,140,66,0.2), transparent 36%), radial-gradient(circle at 18% 18%, rgba(201,95,34,0.18), transparent 30%), radial-gradient(circle at 80% 0%, rgba(255,193,112,0.12), transparent 24%)",
      },
    },
  },
  plugins: [],
};

export default config;
