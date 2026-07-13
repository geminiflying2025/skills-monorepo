import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

import { defineConfig } from '@playwright/test';

const storageState = fileURLToPath(new URL('./.auth/storage-state.json', import.meta.url));

export default defineConfig({
  testDir: './demos',
  testMatch: '**/*.demo.ts',
  timeout: 300_000,
  expect: { timeout: 15_000 },
  preserveOutput: 'always',
  projects: [
    {
      name: 'demos',
      use: {
        browserName: 'chromium',
        baseURL: process.env.BASE_URL || 'https://marketsimulate-ecosystem.chenchen-ai.chatgpt.site/',
        viewport: { width: 1920, height: 1080 },
        deviceScaleFactor: 1,
        locale: 'zh-CN',
        colorScheme: 'light',
        video: 'off',
        storageState: existsSync(storageState) ? storageState : undefined,
      },
    },
  ],
});
