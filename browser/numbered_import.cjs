const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

async function run(origin, fixture) {
    const executablePath = process.env.BROWSER_EXECUTABLE;
    const browser = await chromium.launch(executablePath ? { executablePath } : {
        channel: process.env.BROWSER_CHANNEL || "chrome",
    });
    try {
        const page = await browser.newPage();
        await page.route("**/*", route => new URL(route.request().url()).origin === origin
            ? route.continue() : route.abort());
        async function submit(name, status) {
            const [response] = await Promise.all([
                page.waitForNavigation(),
                page.getByRole("button", { name }).click(),
            ]);
            assert.equal(response.status(), status);
        }

        await page.goto(origin + fixture.overview);
        await page.getByLabel("Benutzername").fill("synthetic-capture");
        await page.getByLabel("Passwort").fill("Synthetic-import-browser-135");
        await submit("Anmelden", 200);
        await page.locator("#id_scan").fill(fixture.scan);
        await submit("Inventarevidenz unveränderlich erfassen", 200);
        await page.getByRole("heading", { name: "Inventarevidenz und gemeinsame Entscheidungen" }).waitFor();
        await page.getByRole("cell", { name: "Stimmen/Other/01_Conflicting.pdf", exact: true }).waitFor();
        await page.getByText("Konflikt: ausdrücklich prüfen", { exact: false }).waitFor();
        await page.locator("#id_choices_text").fill("1=" + fixture.arrangement + "\n2=RESERVE\n3=RESERVE");
        await submit("Entscheidungen speichern – noch nicht übernehmen", 400);
        await page.locator("#id_conflicts_text").fill("1");
        await submit("Entscheidungen speichern – noch nicht übernehmen", 200);
        await page.getByText("Synthetic catalog title", { exact: false }).waitFor();
        await page.getByText("Gemeinsame Reserve", { exact: false }).first().waitFor();
        await page.locator("#id_acknowledge").check();
        const confirmation = page.url();
        const form = await page.locator("#id_acknowledge").evaluate(
            checkbox => Object.fromEntries(new FormData(checkbox.form))
        );
        await submit("Jetzt verbindlich übernehmen", 200);
        await page.getByText("Import bereits genau einmal übernommen.", { exact: false }).waitFor();
        const repeated = await page.request.post(confirmation, { form, maxRedirects: 0 });
        assert.equal(repeated.status(), 302);
        await page.getByRole("link", { name: "Gemeinsame Stückliste öffnen" }).click();
        await page.getByText("Synthetic catalog title", { exact: false }).first().waitFor();

        for (const invalid of [fixture.stale, fixture.corrupt]) {
            assert.equal((await page.goto(origin + invalid)).status(), 409);
            await page.getByText("Vorschlag nicht mehr aktuell oder nicht verwendbar.", { exact: false }).waitFor();
            assert.equal(await page.getByRole("button", { name: "Entscheidungen speichern – noch nicht übernehmen" }).count(), 0);
        }
    } finally {
        await browser.close();
    }
}

run(new URL(process.argv[2]).origin, JSON.parse(process.argv[3])).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
