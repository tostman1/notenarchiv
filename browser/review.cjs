const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

async function check(mode, origin, id, arrangement, instrument, parts) {
    const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const context = await browser.newContext({ serviceWorkers: "block" });
        const external = [], errors = [];
        let previewTail = Promise.resolve();
        await context.route("**/*", async route => {
            const url = new URL(route.request().url());
            if (url.origin !== origin) {
                external.push(route.request().url()); return route.abort();
            }
            if (!url.pathname.startsWith('/archive/preview/')) return route.continue();
            // Synthetic tests serialize preview requests across lazy images and
            // navigations. Complete the response body before releasing the slot;
            // preserve every status and never retry a failed application request.
            const predecessor = previewTail;
            let release;
            previewTail = new Promise(resolve => { release = resolve; });
            try {
                await predecessor;
                const response = await route.fetch({ timeout: 30000, maxRedirects: 0 });
                await response.body();
                await route.fulfill({ response });
            } catch (error) {
                errors.push(`Preview transport failed: ${error.message}`);
                await route.abort();
            } finally {
                release();
            }
        });
        const page = await context.newPage();
        page.on("pageerror", error => errors.push(error.message));
        await page.goto(`${origin}/archive/review/${id}/`);
        assert.equal(new URL(page.url()).pathname, "/login/");
        await page.getByLabel("Benutzername").fill("review-browser");
        await page.getByLabel("Passwort").fill("Synthetic-review-135");
        await page.getByRole("button", { name: "Anmelden" }).click();
        await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
        if (mode === "ocr-unavailable") {
            await page.getByText("OCR ist nicht verfügbar, weil Tesseract", { exact: false }).waitFor();
            assert.ok(await page.getByRole("button", { name: "Alle Seiten lokal mit OCR analysieren" }).isDisabled());
            assert.ok(await page.getByRole("button", { name: "Ausgewählten Bereich lokal analysieren" }).isDisabled());
            assert.ok(await page.getByRole("button", { name: "Bereich als neue unbestätigte Region speichern" }).isEnabled());
        } else if (mode === "ocr-batch") {
            await page.goto(`${origin}/archive/review/`);
            await page.getByText("Ausgewählte Versionen unabhängig mit OCR analysieren", { exact: true }).click();
            const form = page.locator('form:has(input[name="files"])');
            await form.locator(`input[name="files"][value="${id}"]`).check();
            await form.locator('input[name="explicit"]').check();
            await form.locator('button').click();
            await page.getByRole('heading', { name: 'OCR-Stapelauftrag', exact: true }).waitFor();
        } else if (mode === "selection") {
            const selection = page.locator("#ocr-selection");
            const image = page.locator(".ocr-evidence-image");
            await image.scrollIntoViewIfNeeded();
            await image.evaluate(element => element.decode());
            assert.ok(await image.evaluate(element => element.naturalWidth > 0));
            await page.getByRole("button", { name: "Quellseite anzeigen 2", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            assert.equal(await selection.locator('[name="page"]').inputValue(), "2");
            for (const [name, value] of Object.entries({ left: "10", top: "20", right: "80", bottom: "90" })) {
                await selection.locator(`[name="${name}"]`).fill(value);
            }
            await page.getByRole("button", { name: "Ausgewählten Bereich lokal analysieren", exact: true }).click();
            await page.getByText("Wartend", { exact: true }).waitFor();
        } else if (mode === "merge") {
            await page.getByText("Zwei angrenzende Regionen ausdrücklich vereinigen", { exact: true }).click();
            const merge = page.locator('#region-merge');
            const children = await merge.locator('select[name="first_region"] option').evaluateAll(options =>
                options.filter(option => /Version 1$/.test(option.textContent.trim())).map(option => option.value));
            assert.equal(children.length, 2);
            await merge.locator('[name="first_region"]').selectOption(children[0]);
            await merge.locator('[name="second_region"]').selectOption(children[1]);
            await merge.locator('[name="merge_acknowledged"]').check();
            await merge.locator('button').click();
            await page.getByText("Neue vereinigte Region gespeichert – bisherige Regionen unverändert.", { exact: true }).waitFor();
            await page.locator('[data-region-number="1"]').nth(2).waitFor({ state: "attached", timeout: 15000 });
            await page.locator('[data-region-number="2"]').waitFor({ state: "attached", timeout: 15000 });
            assert.equal(await page.locator('[data-region-number="1"]').count(), 3);
            assert.equal(await page.locator('[data-region-number="2"]').count(), 1);
        } else if (mode === "split") {
            const selection = page.locator("#ocr-selection");
            for (const [name, value] of Object.entries({ page: "2", left: "10", top: "20", right: "80", bottom: "90" })) {
                await selection.locator(`[name="${name}"]`).fill(value);
            }
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            await page.getByText("Ausgewählten Bereich ausdrücklich in zwei neue Bereiche teilen", { exact: true }).click();
            await selection.locator('[name="split_axis"]').selectOption("vertical");
            await selection.locator('[name="split_percent"]').fill("50");
            await selection.locator('[name="split_acknowledged"]').check();
            await page.getByRole("button", { name: "Zwei neue unbestätigte Bereiche speichern", exact: true }).click();
            await page.getByText("Zwei neue Bereiche gespeichert – bestehende Bereiche und Freigaben unverändert.", { exact: true }).waitFor();
            await page.locator('[data-region-number="1"]').nth(1).waitFor({ state: "attached", timeout: 15000 });
            await page.locator('[data-region-number="2"]').waitFor({ state: "attached", timeout: 15000 });
            assert.equal(await page.locator('[data-region-number="1"]').count(), 2);
            assert.equal(await page.locator('[data-region-number="2"]').count(), 1);
        } else if (mode === "mixed-authoring") {
            await page.getByText("Originalseiten und Regionen ausdrücklich kombinieren", { exact: true }).click();
            const form = page.locator('#mixed-content');
            await form.locator('[name="edition"]').selectOption({ index: 1 });
            await form.locator('[name="expected_edition_number"]').fill("3");
            await form.locator('[name="selection"]').nth(0).selectOption("page:2");
            const regionValue = await form.locator('[name="selection"]').nth(1).locator('option[value^="region:"]').first().getAttribute('value');
            await form.locator('[name="selection"]').nth(1).selectOption(regionValue);
            await form.locator('[name="selection"]').nth(2).selectOption("page:2");
            for (const [index, rotation] of [[0, "90"], [1, "0"], [2, "270"]]) {
                await form.locator('[name="mixed_orientation"]').nth(index).selectOption(rotation);
            }
            await form.locator('button').click();
            await page.getByRole("link", { name: "Inhaltsvorschlag ansehen – Revision 4", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.equal(await page.locator('#pdf-count').textContent(), "3");
            await page.locator('#pdf-next').click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
        } else if (mode === "mixed-preview") {
            await page.getByRole("link", { name: "Inhaltsvorschlag ansehen – Revision 3", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.equal(await page.locator('#pdf-count').textContent(), "3");
            await page.locator('#pdf-next').click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            await page.locator('#pdf-next').click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="3"]').waitFor();
        } else if (mode === "whole-page") {
            await page.getByText("Originalseiten ohne Regionsaufteilung als Inhaltsfolge speichern", { exact: true }).click();
            const form = page.locator('form:has(input[value="whole_page_content"])');
            await form.locator('[name="edition"]').selectOption({ index: 1 });
            await form.locator('[name="expected_edition_number"]').fill("1");
            await form.locator('[name="page_numbers"]').fill("2,1-2");
            await form.locator('[name="orientation"]').selectOption("180");
            await form.locator('button').click();
            await page.getByRole("link", { name: "Inhaltsvorschlag ansehen – Revision 2", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.equal(await page.locator('#pdf-count').textContent(), "3");
            await page.locator('#pdf-next').click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
        } else if (mode === "content-review") {
            // Settle the unrelated lazy image before requesting the pinned PDF;
            // both deliberately use the same nonblocking native preview slot.
            const sourceImage = page.locator('img[src*="/ocr/"]');
            await sourceImage.scrollIntoViewIfNeeded();
            await sourceImage.evaluate(element => element.decode());
            assert.ok(await sourceImage.evaluate(element => element.naturalWidth > 0));
            await page.getByRole("link", { name: "Inhaltsvorschlag ansehen – Revision 1", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.equal(await page.locator('#pdf-count').textContent(), "2");
            await page.locator('#pdf-next').click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            await page.getByLabel("Ich habe jedes Vorkommen dieser gespeicherten Folge einschließlich Fortsetzungen visuell geprüft.", { exact: true }).check();
            await page.getByRole("button", { name: "Diese Inhaltsrevision als visuell geprüft bestätigen", exact: true }).click();
            await page.getByText("Sichtprüfung dieser Inhaltsrevision gespeichert; noch keine musikalische Freigabe.", { exact: true }).waitFor();
            await page.getByLabel("Ich gebe genau diese geprüfte Inhaltsrevision für neue musikalische Verwendung frei.", { exact: true }).check();
            await page.getByRole("button", { name: "Diese geprüfte Inhaltsrevision musikalisch freigeben", exact: true }).click();
            await page.getByText("Genau diese geprüfte Inhaltsrevision ist musikalisch freigegeben.", { exact: true }).waitFor();
        } else if (mode === "content") {
            await page.getByText("Neue musikalische Inhaltsausgabe anlegen", { exact: true }).click();
            const creation = page.locator('form:has(input[value="content_edition_create"])');
            await creation.locator('[name="arrangement"]').selectOption(arrangement);
            await creation.locator('[name="part"]').selectOption(parts[0]);
            await creation.locator('[name="explicit"]').check();
            await creation.locator('button').click();
            await page.getByText("Regionsfolge als musikalischen Inhaltsvorschlag speichern", { exact: true }).click();
            const content = page.locator('form:has(input[value="region_content"])');
            await content.locator('[name="edition"]').selectOption({ index: 1 });
            await content.locator('[name="expected_edition_number"]').fill("0");
            const revision = await content.locator('select[name="region"]').first().locator('option').nth(1).getAttribute('value');
            await content.locator('select[name="region"]').nth(0).selectOption(revision);
            await content.locator('select[name="region"]').nth(1).selectOption(revision);
            await content.locator('select[name="orientation"]').nth(0).selectOption("90");
            await content.locator('select[name="orientation"]').nth(1).selectOption("270");
            await content.locator('button').click();
            await page.getByText("Inhaltsvorschlag gespeichert – noch nicht inspiziert oder freigegeben.", { exact: true }).waitFor();
        } else if (mode === "region") {
            const draft = page.locator("#ocr-selection");
            await draft.locator('[name="left"]').fill("15");
            await draft.locator('[name="right"]').fill("75");
            await page.locator("#pdf-next").click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            assert.equal(new URL(page.url()).searchParams.get("source_page"), "2");
            assert.equal(await draft.locator('[name="page"]').inputValue(), "1");
            assert.equal(await draft.locator('[name="left"]').inputValue(), "15");
            assert.equal(await draft.locator('[name="right"]').inputValue(), "75");
            assert.equal(await draft.getByRole("button", { name: "Bereich als neue unbestätigte Region speichern", exact: true }).isDisabled(), true);
            await draft.getByRole("button", { name: "Zum Regionsentwurf zurück", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="1"]').waitFor();
            assert.equal(await draft.locator('[name="left"]').inputValue(), "15");
            assert.equal(await draft.getByRole("button", { name: "Bereich als neue unbestätigte Region speichern", exact: true }).isEnabled(), true);
            await draft.getByRole("button", { name: "Ganze ausgewählte Seite", exact: true }).click();
            const selection = page.locator("#ocr-selection");
            for (const [name, value] of Object.entries({ page: "2", left: "10", top: "20", right: "80", bottom: "90" })) {
                await selection.locator(`[name="${name}"]`).fill(value);
            }
            await page.getByRole("button", { name: "Bereich als neue unbestätigte Region speichern", exact: true }).click();
            const saved = page.locator("[data-region-id]");
            await saved.waitFor();
            assert.equal(await saved.getAttribute("data-region-number"), "1");
            await saved.click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            assert.equal(await selection.locator('[name="expected_region_number"]').inputValue(), "1");
            assert.ok(Math.abs(Number(await selection.locator('[name="right"]').inputValue()) - 80) < 0.01);
            await selection.locator('[name="right"]').fill("70");
            await page.locator("#pdf-previous").click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="1"]').waitFor();
            assert.equal(await selection.locator('[name="page"]').inputValue(), "2");
            assert.equal(await selection.locator('[name="expected_region_number"]').inputValue(), "1");
            assert.equal(await selection.locator('[name="right"]').inputValue(), "70");
            await selection.getByRole("button", { name: "Zum Regionsentwurf zurück", exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            await page.getByRole("button", { name: "Bereich als neue unbestätigte Region speichern", exact: true }).click();
            await page.locator('[data-region-number="2"]').waitFor();
            assert.equal(await page.locator('[data-region-number="1"]').count(), 0);
            // Settle the lazy OCR render before requesting another
            // native preview: the application deliberately has one nonblocking slot.
            const precedingImage = page.locator('img[src*="/ocr/"]');
            await precedingImage.scrollIntoViewIfNeeded();
            await precedingImage.evaluate(element => element.decode());
            assert.ok(await precedingImage.evaluate(element => element.naturalWidth > 0));
            await page.getByText("Unbestätigten Regionsauszug ansehen", { exact: false }).click();
            const regionImage = page.locator('img[src*="/region/"]');
            await regionImage.scrollIntoViewIfNeeded();
            await regionImage.evaluate(element => element.decode());
            assert.ok(await regionImage.evaluate(element => element.naturalWidth > 0));
            const sequence = page.locator('form[action$="/regions/"]');
            const revision = await sequence.locator('select[name="region"]').first().locator('option').nth(1).getAttribute('value');
            await sequence.locator('select[name="region"]').nth(0).selectOption(revision);
            await sequence.locator('select[name="region"]').nth(1).selectOption(revision);
            await sequence.locator('select[name="orientation"]').nth(0).selectOption("90");
            await sequence.locator('select[name="orientation"]').nth(1).selectOption("270");
            await page.getByRole('button', { name: 'Unbestätigte Folge vorschauen', exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.equal(await page.locator('#pdf-count').innerText(), '2');
            const pinnedDocument = await page.locator('#pdf-preview').getAttribute('data-document-url');
            assert.deepEqual(new URL(pinnedDocument, origin).searchParams.getAll('orientation'), ['90', '270']);
            await page.getByRole('link', { name: 'Zurück zur Quellprüfung', exact: true }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            await page.locator('[data-region-number="2"]').click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            await page.getByRole("button", { name: "Neue Region statt ausgewählter Region", exact: true }).click();
            assert.equal(await selection.locator('[name="region_id"]').inputValue(), "");
            assert.equal(await selection.locator('[name="expected_region_number"]').inputValue(), "0");
            let releaseDocument;
            const heldDocument = new Promise(resolve => { releaseDocument = resolve; });
            await page.route("**/archive/preview/**/document/", async route => {
                await heldDocument;
                await route.fallback();
            });
            await page.reload({ waitUntil: "domcontentloaded" });
            const pendingRegion = page.locator('[data-region-number="2"]');
            assert.equal(await pendingRegion.isDisabled(), true);
            assert.equal(await page.locator('#ocr-selection [name="region_id"]').inputValue(), "");
            releaseDocument();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            await pendingRegion.click();
            await page.locator('#pdf-preview[data-rendered="true"][data-page="2"]').waitFor();
            assert.equal(await page.locator('#ocr-selection [name="page"]').inputValue(), "2");
        } else if (mode === "inspect") {
            const selection = page.locator("#ocr-selection");
            await selection.locator('[name="left"]').fill("10");
            await selection.locator('[name="right"]').fill("70");
            await page.getByRole("button", { name: "Bereich aufziehen", exact: true }).click();
            const overlay = page.locator(".ocr-selection-overlay");
            assert.equal(await overlay.evaluate(element => getComputedStyle(element).pointerEvents), "auto");
            await overlay.scrollIntoViewIfNeeded();
            const box = await overlay.boundingBox();
            await page.mouse.move(box.x + box.width * 0.1, box.y + box.height * 0.1);
            await page.mouse.down();
            await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.3, { steps: 3 });
            await page.mouse.up();
            assert.ok(Math.abs(Number(await selection.locator('[name="left"]').inputValue()) - 10) < 1);
            assert.ok(Math.abs(Number(await selection.locator('[name="top"]').inputValue()) - 10) < 1);
            assert.ok(Math.abs(Number(await selection.locator('[name="right"]').inputValue()) - 60) < 1);
            assert.ok(Math.abs(Number(await selection.locator('[name="bottom"]').inputValue()) - 30) < 1);
            await page.locator("#pdf-zoom").selectOption("0.75");
            await page.locator('#pdf-preview[data-rendered="true"][data-zoom="0.75"]').waitFor();
            assert.ok(Math.abs(Number(await selection.locator('[name="right"]').inputValue()) - 60) < 1);
            await page.getByRole("button", { name: "Ganze ausgewählte Seite", exact: true }).click();
            assert.equal(await selection.locator('[name="right"]').inputValue(), "100");
            assert.equal(await page.getByRole("button", { name: "Freigabe beauftragen" }).count(), 0);
            const correction = page.locator('form').filter({ has: page.locator('input[name="action"][value="save"]') });
            await correction.getByLabel("Arrangement / Ausgabe", { exact: false }).selectOption(arrangement);
            await page.getByLabel("Instrumentenvarianten", { exact: false }).selectOption(instrument);
            await page.getByLabel("Musikalische Stimmen", { exact: false }).selectOption(parts);
            await page.getByRole("button", { name: "Zuordnung speichern" }).click();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.equal(await page.getByRole("button", { name: "Freigabe beauftragen" }).isDisabled(), true);
            await page.reload();
            await page.locator('#pdf-preview[data-rendered="true"]').waitFor();
            assert.match(await page.locator("#inspection-state").innerText(), /Noch keine eigene/);
            await page.getByLabel("Ich habe alle Seiten", { exact: false }).check();
            await page.getByRole("button", { name: "Visuelle Prüfung speichern" }).click();
            await page.getByText("Von Ihnen für diese Version und Zuordnung visuell geprüft.", { exact: true }).waitFor();
            await page.reload();
            assert.equal(await page.getByRole("button", { name: "Freigabe beauftragen" }).isEnabled(), true);
        } else if (mode === "approve") {
            await page.getByLabel("Diese von mir visuell geprüfte", { exact: false }).check();
            await page.getByRole("button", { name: "Freigabe beauftragen" }).click();
            await page.getByText("Wartend", { exact: true }).waitFor();
        } else {
            assert.match(await page.locator("body").innerText(), /Bestätigt/);
            await page.getByRole("link", { name: "Prüfwarteschlange", exact: true }).first().click();
            assert.equal(await page.getByRole("link", { name: "Version prüfen und zuordnen" }).count(), 0);
        }
        assert.deepEqual(external, []); assert.deepEqual(errors, []);
    } finally { await browser.close(); }
}
check(process.argv[2], new URL(process.argv[3]).origin, process.argv[4], process.argv[5], process.argv[6], process.argv.slice(7))
    .catch(error => { console.error(error); process.exitCode = 1; });
