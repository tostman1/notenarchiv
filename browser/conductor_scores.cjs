const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
async function run(origin, project, conductor, edition) {
 const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
 try {
  const context = await browser.newContext({ serviceWorkers: 'block' });
  await context.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
  const page = await context.newPage(), errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const preparation = `${origin}/exports/projects/${project}/scores/?conductor=${conductor}`;
  await page.goto(preparation);
  await page.getByLabel('Benutzername').fill('synthetic-editions');
  await page.getByLabel('Passwort').fill('Synthetic-conductor-135');
  await Promise.all([page.waitForNavigation({ waitUntil: 'load' }), page.getByRole('button', { name: 'Anmelden' }).click()]);
  assert.equal(await page.locator('select[name="variant"]').inputValue(), 'READING');
  await page.goto(preparation);
  assert.equal(await page.locator('select[name="variant"]').inputValue(), 'READING');
  await page.goto(`${origin}/archive/preview/confirmed/${edition}/`);
  await page.locator('#pdf-preview[data-rendered="true"][data-page="1"]').waitFor();
  assert.equal(await page.locator('#pdf-count').innerText(), '1');
  await page.goto(preparation);
  const token = page.locator('input[name="token"]');
  const original = await token.inputValue();
  await token.evaluate(input => { input.value = 'invalid'; });
  await Promise.all([page.waitForNavigation({ waitUntil: 'load' }),
   page.getByRole('button', { name: 'Geprüfte Ausgabe erstellen' }).click()]);
  assert.ok(await page.getByRole('alert').isVisible());
  await page.goto(preparation);
  assert.notEqual(await page.locator('input[name="token"]').inputValue(), 'invalid');
  assert.ok(original.length > 20);
  await Promise.all([page.waitForNavigation({ waitUntil: 'load' }),
   page.getByRole('button', { name: 'Geprüfte Ausgabe erstellen' }).click()]);
  assert.match(page.url(), /\/exports\/runs\//);
  assert.deepEqual(errors, []);
 } finally { await browser.close(); }
}
run(new URL(process.argv[2]).origin, ...process.argv.slice(3)).catch(error => { console.error(error); process.exitCode = 1; });
