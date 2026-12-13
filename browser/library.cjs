const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");
async function check(origin, id, template, tag) {
    const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const context = await browser.newContext({ serviceWorkers: "block" });
        const external = [], errors = [];
        await context.route("**/*", route => {
            if (new URL(route.request().url()).origin === origin) return route.continue();
            external.push(route.request().url()); return route.abort();
        });
        const page = await context.newPage(); page.on('pageerror', error => errors.push(error.message));
        await page.goto(`${origin}/archive/library/`);
        assert.equal(new URL(page.url()).pathname, '/login/');
        await page.getByLabel('Benutzername').fill('library-browser');
        await page.getByLabel('Passwort').fill('Synthetic-library-135');
        await page.getByRole('button', { name: 'Anmelden' }).click();
        await page.waitForLoadState('load');
        let releaseScript;
        const scriptHeld = new Promise(resolve => { releaseScript = resolve; });
        await page.route('**/static/archive/library.js', async route => {
            await scriptHeld;
            await route.continue();
        }, { times: 1 });
        await page.reload({ waitUntil: 'commit' });
        const search = page.getByRole('textbox', { name: /^Titel oder Alias/ });
        try {
            await search.fill('ａｂ');
        } finally {
            releaseScript();
        }
        await page.waitForFunction(() => document.querySelector('#library-results').dataset.query === 'ａｂ'
            && document.querySelectorAll('#library-results tbody tr').length === 4);
        assert.match(await page.locator('#library-results').innerText(), /Fuchsgraben Polka/);
        await search.fill('graben');
        await page.waitForFunction(() => document.querySelector('#library-results').dataset.query === 'graben'
            && document.querySelectorAll('#library-results tbody tr').length === 1);
        assert.match(await page.locator('#library-results').innerText(), /Fuchsgraben Polka/);
        await page.getByText('Weitere Filter', { exact: true }).click();
        const tagSelect = page.locator('select[name="tag"]');
        const tagGroup = tagSelect.locator('..');
        await tagGroup.getByRole('searchbox').fill('ＦＥＳＴ');
        assert.ok(await tagSelect.locator('option').filter({ hasText: 'Probe' }).evaluate(option => option.hidden));
        await tagSelect.selectOption(tag);
        await page.waitForURL(url => url.searchParams.get('tag') === tag);
        const activeRow = page.locator('#library-results tbody a').first();
        await activeRow.click();
        const originalSelection = new URL(page.url()).searchParams.get('selected');
        assert.ok(originalSelection);
        await page.getByText('Filteranzeige einstellen', { exact: true }).click();
        const genres = page.getByRole('checkbox', { name: 'Genres', exact: true });
        assert.ok(await genres.isChecked());
        await page.getByRole('checkbox', { name: 'Schlagwörter', exact: true }).uncheck();
        await page.getByRole('group', { name: 'Sichtbare Tabellenspalten' })
            .getByRole('checkbox', { name: 'Archivmaterial', exact: true }).uncheck();
        await page.getByRole('button', { name: 'Filteranzeige speichern' }).click();
        await page.getByText('Die Filteranzeige wurde gespeichert.').waitFor();
        assert.equal(new URL(page.url()).searchParams.get('selected'), originalSelection);
        assert.equal(await activeRow.getAttribute('aria-current'), 'true');
        assert.equal(await tagSelect.count(), 0);
        assert.equal(await page.getByRole('columnheader', { name: 'Archivmaterial', exact: true }).count(), 0);
        await page.getByText('Filteranzeige einstellen', { exact: true }).click();
        assert.ok(await genres.isChecked());
        assert.ok(!(await page.getByRole('checkbox', { name: 'Schlagwörter', exact: true }).isChecked()));
        await page.getByRole('link', { name: /Filter entfernen.*Festmusik/ }).waitFor();
        await page.locator('#library-results tbody a').click();
        await page.locator('#library-selection').getByRole('heading', { name: 'Fuchsgraben Polka' }).waitFor();
        assert.equal(await page.locator('#library-results tbody a').getAttribute('aria-current'), 'true');
        const selected = new URL(page.url()).searchParams.get('selected');
        await page.getByRole('link', { name: 'Stimmen und Ausgaben öffnen' }).press('Enter');
        assert.match(await page.locator('main').innerText(), /02:30/);
        await page.getByRole('link', { name: 'Notenbibliothek', exact: true }).last().click();
        assert.equal(new URL(page.url()).searchParams.get('tag'), tag);
        assert.equal(new URL(page.url()).searchParams.get('selected'), selected);
        await page.goto(`${origin}/archive/library/?q=abba&selected=${selected}`);
        await page.getByText('Das ausgewählte Arrangement ist auf dieser Ergebnisseite nicht verfügbar.').waitFor();
        assert.equal(await page.getByRole('link', { name: 'Stimmen und Ausgaben öffnen' }).count(), 0);
        await page.goBack();
        await page.getByText('Weitere Filter', { exact: true }).click();
        await page.getByRole('link', { name: 'Alle Filter anzeigen' }).click();
        assert.deepEqual(await tagSelect.evaluate(select => Array.from(select.selectedOptions, row => row.value)), [tag]);
        await page.getByRole('link', { name: 'Bevorzugte Filter anzeigen' }).click();
        assert.equal(await tagSelect.count(), 0);
        await page.getByRole('link', { name: /Filter entfernen.*Festmusik/ }).click();
        assert.equal(new URL(page.url()).searchParams.has('tag'), false);
        assert.equal(new URL(page.url()).searchParams.get('q'), 'graben');
        await page.goto(`${origin}/archive/library/${id}/`);
        assert.match(await page.locator('body').innerText(), /Erwartung unbekannt/);
        assert.match(await page.locator('body').innerText(), /Bestätigt und hash-geprüft/);
        await page.getByLabel('Besetzungsvorlage', { exact: false }).selectOption(template);
        await page.getByRole('button', { name: 'Vorlage übernehmen', exact: true }).click();
        await page.getByText('Die Besetzung wurde als unabhängige Erwartungsliste übernommen.').waitFor();
        await page.goto(`${origin}/archive/library/${id}/`);
        assert.match(await page.locator('body').innerText(), /Erforderliche Stimmen fehlen oder sind ungeprüft/);
        assert.match(await page.locator('tbody').innerText(), /Fehlend/);
        await page.reload();
        assert.equal(await page.locator('tbody tr').count(), 2);
        await page.goto(`${origin}/archive/library/?q=abba&selected=${id}`);
        await page.getByRole('link', { name: 'Stimmen und Ausgaben öffnen' }).press('Enter');
        const arrangementPath = new URL(page.url()).pathname;
        await page.getByRole('link', { name: 'PDF-Vorschau', exact: true }).first().press('Enter');
        await page.getByRole('link', { name: 'Zurück zu Stimmen und Ausgaben', exact: true }).press('Enter');
        assert.equal(new URL(page.url()).pathname, arrangementPath);
        assert.equal(new URL(page.url()).searchParams.get('from_selection'), '1');
        await page.getByRole('link', { name: 'Notenbibliothek', exact: true }).last().press('Enter');
        assert.equal(new URL(page.url()).searchParams.get('q'), 'abba');
        assert.equal(new URL(page.url()).searchParams.get('selected'), id);
        assert.deepEqual(external, []); assert.deepEqual(errors, []);
    } finally { await browser.close(); }
}
check(new URL(process.argv[2]).origin, process.argv[3], process.argv[4], process.argv[5]).catch(error => {
    console.error(error); process.exitCode = 1;
});
