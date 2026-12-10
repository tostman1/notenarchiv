const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright-core");

async function run(origin, source) {
    const executablePath = process.env.BROWSER_EXECUTABLE;
    const browser = await chromium.launch(executablePath ? { executablePath } : { channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
        const screenshot = async name => {
            if (process.env.EDITOR_EVIDENCE_DIR) {
                await page.screenshot({ path: path.join(process.env.EDITOR_EVIDENCE_DIR, name), fullPage: true });
            }
        };
        const errors = [];
        page.on("pageerror", error => errors.push(error.message));
        await page.route("**/*", route => {
            const url = new URL(route.request().url());
            return url.origin === origin || url.protocol === "data:" ? route.continue() : route.abort();
        });
        await page.goto(origin + "/archive/enhancement/" + source + "/");
        await page.getByLabel("Benutzername").fill("synthetic-editions");
        await page.getByLabel("Passwort").fill("Synthetic-enhancement-135");
        await page.getByRole("button", { name: "Anmelden" }).click();
        await page.getByRole("button", { name: "Nebeneinander" }).waitFor();
        await screenshot("scan-initial.png");
        await page.getByText("Profil und erweiterte Formulareinstellungen").click();
        await page.getByLabel("Rand beim Beschnitt (mm)").fill("8");
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        for (const name of ["Originalseite", "Aufbereitete Seite"]) {
            const image = page.getByRole("img", { name });
            await image.waitFor();
            await image.evaluate(element => element.decode());
            assert.ok(await image.evaluate(element => element.naturalWidth > 100));
        }
        await page.getByText("Profil und erweiterte Formulareinstellungen").click();
        await page.getByLabel("Name für neues Profil").fill("Synthetisches Testprofil");
        await page.getByRole("button", { name: "Als neues Profil speichern" }).click();
        await page.getByLabel("Gespeichertes Profil").waitFor();
        assert.equal(Number(await page.getByLabel("Rand beim Beschnitt (mm)").inputValue()), 8);

        await page.getByRole("button", { name: "Bearbeitungsbereich vergrößern" }).click();
        assert.equal(await page.locator("#scan-editor").evaluate(node => node.classList.contains("preview-expanded")), true);
        await page.keyboard.press("Escape");
        const suggested = JSON.parse(await page.locator("#scan-editor-data").textContent());
        assert.equal(suggested.applied, null);
        assert.ok(suggested.frame[0][0] > .05);
        await page.getByRole("button", { name: "Erkannten Papierrahmen übernehmen" }).click();
        const draft = JSON.parse(await page.locator("#id_pages").inputValue());
        assert.deepEqual(draft["1"].corners, suggested.frame);
        await page.getByRole("button", { name: "Ganze Seite als Rahmen verwenden" }).click();
        await page.getByRole("button", { name: "Vorher", exact: true }).click();
        const corner = page.getByRole("button", { name: "Oben links", exact: true });
        await corner.focus();
        await corner.press("Shift+ArrowRight");
        await page.getByRole("button", { name: "Obere Kante", exact: true }).press("Shift+ArrowDown");
        await page.getByLabel("Drehung (Grad)", { exact: true }).fill("-2.8");
        await page.getByLabel("Tonwerte", { exact: true }).selectOption("gray");
        await page.getByRole("button", { name: "Nächste Seite" }).click();
        await page.getByRole("button", { name: "Ganze Seite als Rahmen verwenden" }).click();
        assert.equal(await page.locator("#id_page_number").inputValue(), "2");
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        const receipt = async () => JSON.parse(await page.locator("#scan-preview-receipt").textContent());
        const a3 = await receipt();
        assert.equal(a3.source_page, 2);
        assert.ok(Math.abs(a3.geometry.output_size_mm[0] - 297) < 0.1);
        assert.ok(Math.abs(a3.geometry.output_size_mm[1] - 420) < 0.1);

        await page.getByRole("button", { name: "Vorherige Seite" }).click();
        await page.getByRole("button", { name: "Nachher", exact: true }).click();
        assert.equal(await page.getByRole("img", { name: "Originalseite" }).count(), 0);
        const first = await receipt();
        assert.equal(first.source_page, 1);
        assert.equal(first.geometry.tone, "gray");
        assert.ok(first.geometry.source_corners[0][0] > 0.009);
        assert.ok(first.geometry.source_corners[0][1] > 0.009);
        await page.getByRole("img", { name: "Aufbereitete Seite" }).waitFor();
        await page.getByRole("button", { name: "Nebeneinander" }).click();
        await screenshot("scan-reviewed-comparison.png");
        await page.getByText("Eckpunkte und Beschnitt in Prozent").click();
        await page.getByLabel("Oben links X", { exact: true }).fill("100");
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        await page.getByText("Die Vorschau zeigt die Profileinstellungen.", { exact: false }).waitFor();
        await page.getByRole("button", { name: "Ganze Seite als Rahmen verwenden" }).click();
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        assert.equal((await receipt()).source_page, 1);
        await page.goto(origin + "/archive/enhancement/" + source + "/");
        await page.getByText("Profil und erweiterte Formulareinstellungen").click();
        await page.locator("#id_corners").fill("[[0.1,0.1],[0.9,0.1],[0.9,0.9],[0.1,0.9]]");
        await page.locator("#id_gray").check();
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        const legacyFrame = await receipt();
        assert.equal(legacyFrame.source_page, 1);
        await page.getByText("Graustufen aktiv.", { exact: false }).waitFor();
        await page.getByRole("button", { name: "Nächste Seite" }).click();
        assert.equal(await page.locator("#id_page_number").inputValue(), "2");
        assert.equal(await page.locator("#id_frame_page").inputValue(), "1");
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        assert.equal(await page.locator("#scan-preview-receipt").count(), 0);
        await page.getByRole("button", { name: "Vorherige Seite" }).click();
        assert.deepEqual(await receipt(), legacyFrame);
        await page.goto(origin + "/archive/review/" + source + "/?page=2");
        await page.locator('#pdf-preview[data-rendered=true][data-page="2"]').waitFor();
        await page.getByRole("link", { name: "Scanqualität und Ähnlichkeit prüfen" }).click();
        await page.getByRole("heading", { name: "Scanqualität und Ähnlichkeit" }).waitFor();
        await page.getByRole("button", { name: "Scananalyse anfordern" }).click();
        await page.getByText("Scanqualität und Ähnlichkeit prüfen", { exact: true }).waitFor();
        assert.deepEqual(errors, []);
    } finally {
        await browser.close();
    }
}

run(new URL(process.argv[2]).origin, process.argv[3]).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
