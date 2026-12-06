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
    } finally {
        await browser.close();
    }
}

run(new URL(process.argv[2]).origin, process.argv[3]).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
