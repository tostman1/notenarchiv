const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

async function check(origin, watch) {
    const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const context = await browser.newContext({ serviceWorkers: "block" });
        const external = [], errors = [];
        await context.route("**/*", route => {
            if (new URL(route.request().url()).origin === origin) return route.continue();
            external.push(route.request().url()); return route.abort();
        });
        const page = await context.newPage();
        page.on("pageerror", error => errors.push(error.message));
        await page.goto(`${origin}/archive/inbox/`);
        assert.equal(new URL(page.url()).pathname, "/login/");
        await page.getByLabel("Benutzername").fill("inbox-browser");
        await page.getByLabel("Passwort").fill("Synthetic-inbox-135");
        await page.getByRole("button", { name: "Anmelden" }).click();
        assert.match(await page.locator("body").innerText(), /Globale Beobachtung deaktiviert/);
        await page.getByRole("link", { name: "Beobachtungsstandort anlegen", exact: true }).click();
        await page.getByLabel("RAW-Unterordner beobachten").fill("Browser second");
        await page.getByRole("button", { name: "Standort anlegen", exact: true }).click();
        await page.getByText("Browser second", { exact: true }).waitFor();

        await page.goto(`${origin}/archive/inbox/${watch}/edit/`);
        const stale = await context.newPage();
        stale.on("pageerror", error => errors.push(error.message));
        await stale.goto(page.url());
        await page.getByLabel("Stabilitätsfenster in Sekunden").fill("45");
        await page.getByRole("button", { name: "Einstellungen speichern" }).click();
        await stale.getByLabel("Stabilitätsfenster in Sekunden").fill("60");
        const conflict = stale.waitForResponse(response => response.request().method() === "POST");
        await stale.getByRole("button", { name: "Einstellungen speichern" }).click();
        assert.equal((await conflict).status(), 409);
        assert.equal(await stale.getByLabel("Stabilitätsfenster in Sekunden").inputValue(), "45");
        await page.goto(`${origin}/archive/inbox/${watch}/history/`);
        assert.match(await page.locator("body").innerText(), /Freigabe separat prüfen/);
        await page.getByRole("cell", { name: "Synthetic inbox/pending.pdf · Frühere Generation", exact: true }).waitFor();
        await page.getByRole("link", { name: "Manuell indizieren", exact: true }).click();
        assert.equal(new URL(page.url()).pathname, "/archive/index/");
        assert.deepEqual(external, []);
        assert.deepEqual(errors, []);
    } finally { await browser.close(); }
}
check(new URL(process.argv[2]).origin, process.argv[3]).catch(error => {
    console.error(error); process.exitCode = 1;
});
