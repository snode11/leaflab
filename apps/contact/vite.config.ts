import { defineConfig } from 'vite';
import { fileURLToPath } from 'node:url';

export default defineConfig({
  base: '/contact/',
  build: {
    outDir: fileURLToPath(new URL('../../src/leaflab/web/contact/', import.meta.url)),
    emptyOutDir: true,
    sourcemap: false,
    target: ['es2022', 'safari16.4'],
    assetsInlineLimit: 0,
    cssCodeSplit: false,
  },
});
