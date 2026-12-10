const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright-core");

async function refreshUntil(page, locator) {
    for (let attempt = 0; attempt < 120 && !(await locator.count()); attempt++) {
        await page.waitForTimeout(250);
        await page.reload({ waitUntil: "domcontentloaded" });
    }
    await locator.waitFor({ timeout: 5000 });
}

async function prepareScan(page) {
    const compare = page.getByRole("button", { name: "Vorher und nachher vergleichen" });
    await page.getByRole("button", { name: "Ganze Seite als Rahmen verwenden" }).click();
    await page.getByLabel("Tonwerte", { exact: true }).selectOption("adaptive");
    await compare.click();
    await page.getByRole("button", { name: "Nachher", exact: true }).click();
    await page.getByRole("img", { name: "Aufbereitete Seite" }).waitFor();
    for (const number of [2, 3]) {
        await page.getByRole("button", { name: "Nächste Seite" }).click();
        assert.equal(await page.locator("#id_page_number").inputValue(), String(number));
        await page.getByRole("button", { name: "Ganze Seite als Rahmen verwenden" }).click();
    }
    await compare.click();
    await page.locator("#scan-preview-receipt").waitFor({ state: "attached" });
    await page.getByRole("button", { name: "Neue Bearbeitung zur Prüfung erstellen" }).click();
    const result = page.getByRole("link", { name: "Neue Bearbeitung visuell prüfen" });
    await refreshUntil(page, result);
    await result.click();
    const edit = page.getByRole("link", { name: "Bereiche und Seiten aus dieser Bearbeitung auswählen" });
    // The derivative review requests its own PDF. Finish before opening the editor.
    await page.locator("#pdf-preview[data-rendered=true]").waitFor();
    await edit.click();
}

async function generateProject(page, origin, preference, preflight) {
    await page.goto(origin + preference);
    await page.getByRole("button", { name: "Diese bestätigte Inhaltsausgabe bevorzugen" }).click();
    await page.goto(origin + preflight);
    await page.locator('input[name="participants"]').check();
    await page.getByRole("button", { name: "Auswahl prüfen" }).click();
    await page.getByRole("link", { name: "Bestätigte logische Inhaltsausgabe ansehen" }).waitFor();
    await page.getByRole("button", { name: "Persönliche Mappen verbindlich erstellen" }).click();
    await page.getByRole("link", { name: "Ergebnis und Auftrag öffnen" }).click();
    const reading = page.getByRole("link", { name: "Persönliche Lese-PDF herunterladen" });
    await refreshUntil(page, reading);
    const [download] = await Promise.all([page.waitForEvent("download"), reading.click()]);
    assert.equal(await download.failure(), null);
    assert.equal(download.suggestedFilename(), "Lese-PDF.pdf");
    if (process.env.EDITOR_EVIDENCE_DIR) {
        await download.saveAs(path.join(process.env.EDITOR_EVIDENCE_DIR, "synthetic-project-reading.pdf"));
    }
}

const ready = (page, number) => page.locator(`#pdf-preview[data-rendered=true][data-page="${number}"]`).waitFor();

async function inspectAndConfirm(page, count) {
    await page.getByRole("button", { name: "Vorschlag zur Sichtprüfung öffnen" }).click();
    await page.getByRole("heading", { name: "Gespeicherter Inhaltsvorschlag – Sichtprüfung" }).waitFor();
    await ready(page, 1);
    for (let number = 2; number <= count; number++) {
        await page.getByRole("button", { name: "Nächste Seite" }).click();
        await ready(page, number);
    }
    const confirm = page.getByRole("button", { name: "Diese geprüfte Inhaltsrevision musikalisch freigeben" });
    assert.equal(await confirm.count(), 0);
    await page.locator('[name="visually_reviewed"]').check();
    await page.getByRole("button", { name: "Diese Inhaltsrevision als visuell geprüft bestätigen" }).click();
    await ready(page, 1);
    await page.locator('form[action$="/confirm/"]').getByRole("checkbox").check();
    await confirm.click();
    await page.getByText("Genau diese geprüfte Inhaltsrevision ist musikalisch freigegeben.").waitFor();
    await ready(page, 1);
}

async function run(origin, editorUrl, edition, archiveUrl, scoreJson, preference, preflight) {
    const executablePath = process.env.BROWSER_EXECUTABLE;
    const browser = await chromium.launch(executablePath ? { executablePath } : { channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
        const errors = [];
        page.on("pageerror", error => errors.push(error.message));
        await page.route("**/*", route => {
            const url = new URL(route.request().url());
            return url.origin === origin || url.protocol === "data:" ? route.continue() : route.abort();
        });
        await page.goto(origin + editorUrl);
        await page.getByLabel("Benutzername").fill("synthetic-editions");
        await page.getByLabel("Passwort").fill("Synthetic-enhancement-135");
        await page.getByRole("button", { name: "Anmelden" }).click();
        if (preflight) await prepareScan(page);
        const processedUrl = page.url();
        await ready(page, 1);
        await page.getByLabel("Musikalische Inhaltsausgabe").selectOption(edition);
        await page.getByRole("button", { name: "Lesebereich vergrößern" }).click();
        assert.equal(await page.locator("#processed-workspace.preview-expanded").count(), 1);
        await page.keyboard.press("Escape");
        await ready(page, 1);

        await page.getByRole("button", { name: "Bereich aufziehen" }).click();
        const box = await page.locator("#pdf-canvas").boundingBox();
        await page.mouse.move(box.x + box.width * .1, box.y + box.height * .1);
        await page.mouse.down();
        await page.mouse.move(box.x + box.width * .85, box.y + Math.min(box.height * .4, 350), { steps: 4 });
        await page.mouse.up();
        await page.getByRole("button", { name: "Bereich aufziehen" }).click();
        await page.getByRole("button", { name: "Auswahl oben links verschieben" }).press("Shift+ArrowRight");
        await page.getByRole("button", { name: "Ganze Auswahl verschieben" }).press("Shift+ArrowDown");
        const top = Number(await page.getByLabel("Oben (%)").inputValue());
        const left = Number(await page.getByLabel("Links (%)").inputValue());
        assert.ok(left > 10 && left < 12);
        assert.ok(top > 10 && top < 12);
        await page.getByLabel("Regionsname").fill("Leise Solostimme");
        await page.getByRole("button", { name: "Ausschnitt hinzufügen" }).click();

        await page.getByRole("button", { name: "Nächste Seite" }).click();
        await ready(page, 2);
        await page.getByLabel("Regionsname").fill("Partitur A3");
        await page.getByRole("button", { name: "Ganze Seite hinzufügen" }).click();
        await page.getByRole("button", { name: "Nach oben" }).click();
        const sequence = page.locator("#processed-items li");
        assert.match(await sequence.nth(0).textContent(), /Partitur A3.*Seite 2/);
        assert.match(await sequence.nth(1).textContent(), /Leise Solostimme.*Seite 1/);
        await sequence.nth(1).getByRole("button").click();
        await ready(page, 1);
        assert.ok(Math.abs(Number(await page.getByLabel("Links (%)").inputValue()) - left) < .02);
        if (process.env.EDITOR_EVIDENCE_DIR) {
            await page.screenshot({ path: path.join(process.env.EDITOR_EVIDENCE_DIR, "processed-regions.png"), fullPage: true });
        }
        await inspectAndConfirm(page, 2);
        await page.goto(origin + archiveUrl);
        await ready(page, 1);
        for (const score of JSON.parse(scoreJson)) {
            await page.goto(processedUrl);
            await ready(page, 1);
            await page.getByLabel("Musikalische Inhaltsausgabe").selectOption(score.edition);
            const pager = page.locator("#pdf-page");
            await pager.fill(String(score.page));
            await pager.press("Tab");
            await ready(page, score.page);
            await page.getByLabel("Regionsname").fill(score.label);
            await page.getByRole("button", { name: "Ganze Seite hinzufügen" }).click();
            await inspectAndConfirm(page, 1);
            await page.goto(origin + score.archive);
            await page.getByText(score.label, { exact: false }).first().waitFor();
            await ready(page, 1);
        }
        if (preflight) await generateProject(page, origin, preference, preflight);
        assert.deepEqual(errors, []);
    } finally {
        await browser.close();
    }
}

run(new URL(process.argv[2]).origin, ...process.argv.slice(3)).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
