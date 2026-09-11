import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],

  // The site is served from https://arrchaa.github.io/olpheum/ rather than the
  // domain root, so every asset URL needs this prefix. Without it the deployed
  // page loads blank because it looks for /assets/... instead of /olpheum/assets/...
  base: '/olpheum/',

  build: {
    // GitHub Pages is configured to serve the site from this folder on `main`.
    outDir: 'docs',
    emptyOutDir: true,
  },
});
