// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // Use relative paths so the build works when served from any directory.
  base: './',
  server: {
    port: 5173,
    // Live tab: the local proxy (npm run live) keeps the key on the server.
    proxy: { '/api': 'http://127.0.0.1:8787' },
  },
  preview: { port: 4173 },
  // This demo app can use a single bundle.
  build: { chunkSizeWarningLimit: 900 },
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts', 'server/**/*.test.mjs', 'scripts/**/*.test.ts'],
  },
});
