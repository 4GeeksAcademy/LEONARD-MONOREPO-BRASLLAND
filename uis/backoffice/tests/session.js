import { readFileSync } from 'node:fs';

const session = readFileSync(new URL('../../../packages/shared/auth/session.ts', import.meta.url), 'utf8');
const TOKEN_KEY = session.match(/TOKEN_KEY = "([^"]+)"/)[1];
const credentials = { email: 'tester@example.com', password: 'Correct-password-123' };

/** Sign in before the page loads, and send /api/backend/* to the API as the Next.js server does. Returns the headers of the session. */
export async function signIn(page) {
  await page.request.post('/users', { data: credentials });
  const response = await page.request.post('/auth/login', { data: credentials });
  const { access_token: token } = await response.json();
  await page.addInitScript(([key, value]) => localStorage.setItem(key, value), [TOKEN_KEY, token]);
  await page.route('**/api/backend/**', async route => {
    const url = route.request().url().replace('/api/backend', '');
    await route.fulfill({ response: await route.fetch({ url }) });
  });
  return { Authorization: `Bearer ${token}` };
}
