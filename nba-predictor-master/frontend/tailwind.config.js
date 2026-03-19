/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        court: {
          950: "#08131f",
          900: "#10253d",
          800: "#173756",
          700: "#1f4d74",
        },
        accent: {
          gold: "#f6b73c",
          teal: "#58d6c5",
          coral: "#ff7b68",
        },
      },
      boxShadow: {
        glow: "0 18px 50px rgba(13, 36, 58, 0.26)",
      },
      backgroundImage: {
        "scoreboard-grid":
          "linear-gradient(rgba(255,255,255,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.05) 1px, transparent 1px)",
      },
    },
  },
  plugins: [],
};
