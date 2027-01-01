import { defineConfig } from "vite";

// Builds one file, static/scan.js, which Flask serves like any other.
export default defineConfig({
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    outDir: "../static",
    emptyOutDir: false, // style.css lives there too
    lib: { entry: "main.tsx", formats: ["es"], fileName: () => "scan.js" },
  },
});
