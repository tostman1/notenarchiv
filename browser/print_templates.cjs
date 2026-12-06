const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

async function run(origin) {
    const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
    try {
        const page = await browser.newPage();
        await page.route('**/*', route =>
            new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
        await page.goto(origin + '/print-templates/');
        await page.getByLabel('Benutzername').fill('template-browser');
        await page.getByLabel('Passwort').fill('Synthetic-template-135');
        await page.getByRole('button', { name: 'Anmelden' }).click();
        await page.getByRole('link', { name: 'Druckvorlage anlegen' }).click();
        await page.getByLabel('Name', { exact: true }).fill('Duplex-Test');
        await page.getByLabel('Blattseiten').selectOption({ label: 'Beidseitig' });
        await page.getByLabel('Letzte Rückseite leer ergänzen, falls unbenutzt').check();
        await page.getByRole('button', { name: 'Beispielvorschau aktualisieren' }).click();
        await page.locator('figcaption').filter({ hasText: 'Blatt 2 · Rückseite' }).waitFor();
        assert.equal(await page.locator('figure').count(), 4);
        await page.getByRole('button', { name: 'Druckvorlage speichern' }).click();
        await page.getByRole('heading', { name: 'Duplex-Test' }).waitFor();
        await page.getByRole('link', { name: 'Duplizieren' }).click();
        await page.getByLabel('Name', { exact: true }).fill('Duplex-Kopie');
        await page.getByRole('button', { name: 'Druckvorlage speichern' }).click();
        await page.getByRole('heading', { name: 'Duplex-Kopie' }).waitFor();
    } finally {
        await browser.close();
    }
}

run(new URL(process.argv[2]).origin).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
