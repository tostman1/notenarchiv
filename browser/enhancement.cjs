const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

async function run(origin, source) {
    const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const page = await browser.newPage();
        await page.route("**/*", route => {
            const url = new URL(route.request().url());
            return url.origin === origin || url.protocol === "data:" ? route.continue() : route.abort();
        });
        await page.goto(origin + "/archive/enhancement/" + source + "/");
        await page.getByLabel("Benutzername").fill("synthetic-editions");
        await page.getByLabel("Passwort").fill("Synthetic-enhancement-135");
        await page.getByRole("button", { name: "Anmelden" }).click();
        await page.getByLabel("Rand beim Beschnitt (mm)").fill("8");
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        for (const name of ["Originalseite", "Aufbereitete Seite"]) {
            const image = page.getByRole("img", { name });
            await image.waitFor();
            await image.evaluate(element => element.decode());
            assert.ok(await image.evaluate(element => element.naturalWidth > 100));
        }
        await page.getByLabel("Name für neues Profil").fill("Synthetisches Testprofil");
        await page.getByRole("button", { name: "Als neues Profil speichern" }).click();
        await page.getByLabel("Gespeichertes Profil").waitFor();
        assert.equal(Number(await page.getByLabel("Rand beim Beschnitt (mm)").inputValue()), 8);

        await page.getByLabel("Optionale Eckpunkte der Vorschauseite").fill("[[0,0],[1,0],[1,1],[0,1]]");
        await page.getByLabel("Zusätzliche Drehung des Rahmens (Grad)").fill("-2.8");
        await page.getByRole("button", { name: "Vorher und nachher vergleichen" }).click();
        await page.getByText("Manueller Rahmen.", { exact: false }).waitFor();
        await page.getByRole("img", { name: "Aufbereitete Seite" }).waitFor();
        await page.goto(origin + "/archive/review/" + source + "/");
        await page.getByRole("link", { name: "Scanqualität und Ähnlichkeit prüfen" }).click();
        await page.getByRole("heading", { name: "Scanqualität und Ähnlichkeit" }).waitFor();
        await page.getByRole("button", { name: "Scananalyse anfordern" }).click();
        await page.getByText("Scanqualität und Ähnlichkeit prüfen", { exact: true }).waitFor();
    } finally {
        await browser.close();
    }
}

run(new URL(process.argv[2]).origin, process.argv[3]).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
