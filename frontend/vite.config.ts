/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', '');
  const backend = env.VITE_BACKEND_URL || 'http://127.0.0.1:8010';
  return {
    plugins: [react()],
    server: {
      port: Number(env.VITE_PORT || 5180),
      strictPort: true,
      proxy: { '/api': { target: backend, changeOrigin: false } },
    },
    preview: { port: 5181, proxy: { '/api': backend } },
    build: { chunkSizeWarningLimit: 1500, sourcemap: false },
    test: {
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts'],
      globals: false,
      testTimeout: 20000,
      css: false,
    },
  };
});
