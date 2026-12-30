import { defineConfig } from '@playwright/test';
import { randomBytes } from 'node:crypto';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '../..');

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:8012', browserName: 'chromium' },
  webServer: {
    command: 'uv run --project services/api uvicorn services.api.app.main:app --host 127.0.0.1 --port 8012',
    cwd: root,
    url: 'http://127.0.0.1:8012/health',
    reuseExistingServer: false,
    timeout: 30000,
    env: {
      JWT_SECRET_KEY: randomBytes(48).toString('hex'),
      AUTH_DB_PATH: path.join(root, `uis/backoffice/test-results/auth-${process.pid}.json`),
      SUPPLIERS_DB_PATH: path.join(root, `uis/backoffice/test-results/suppliers-${process.pid}.json`),
    },
  },
});