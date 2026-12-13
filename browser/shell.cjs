const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright-core");

async function smoke(origin) {
    const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chrome" });
    try {
        const context = await browser.newContext({ serviceWorkers: "block" });
        const external = [];
        const styles = [];
        await context.route("**/*", route => {
            if (new URL(route.request().url()).origin === origin) return route.continue();
            external.push(route.request().url());
            return route.abort();
        });
        const page = await context.newPage();
        page.on("response", response => {
            if (response.request().resourceType() === "stylesheet") styles.push(response.status());
        });
        await page.goto(origin);
        assert.equal(new URL(page.url()).pathname, "/login/");
        assert.equal(await page.getByRole("navigation").count(), 0);
        await page.keyboard.press("Tab");
        assert.equal(await page.locator(":focus").innerText(), "Zum Inhalt");
        await page.keyboard.press("Enter");
        assert.equal(await page.locator(":focus").getAttribute("id"), "inhalt");

        await page.getByLabel("Benutzername").fill("smoke-archivist");
        await page.getByLabel("Passwort").fill("invalid");
        await page.getByRole("button", { name: "Anmelden" }).click();
        await page.getByRole("alert").getByText("Benutzername oder Passwort ist falsch.").waitFor();
        await page.getByLabel("Passwort").fill("Synthetic-smoke-135");
        await page.getByRole("button", { name: "Anmelden" }).click();
        await page.getByRole("heading", { name: "Übersicht" }).waitFor();
        await page.reload();
        const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
        assert.deepEqual(await nav.getByRole("link").allTextContents(), [
            "Übersicht", "Notenarchiv", "Eingang und Prüfung", "Projekte", "Ausgaben", "Stammdaten", "Einstellungen",
        ]);
        assert.equal(await nav.locator('[aria-current="page"]').innerText(), "Übersicht");
        assert.equal(await nav.getByText("Debug / Logs").count(), 0);
        assert.equal((await page.request.get(`${origin}/diagnostics/`)).status(), 404);
        assert.equal(await page.locator(".dashboard").evaluate(el => getComputedStyle(el).display), "grid");
        if (process.env.SCREENSHOT_DIR) {
            fs.mkdirSync(process.env.SCREENSHOT_DIR, { recursive: true });
            for (const [width, height] of [[1366, 768], [1920, 1080]]) {
                await page.setViewportSize({ width, height });
                await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, `preview-${width}.png`), fullPage: true });
            }
        }
        await page.goto(`${origin}/projects/new/?from=overview`);
        const draft = page.locator('main input[name="name"]');
        await draft.fill("Synthetischer ungespeicherter Entwurf");
        const switcher = page.locator("[data-experience-switch]");
        const apply = switcher.getByRole("button", { name: "Anwenden" });
        for (const [choice, visibleHelp] of [["guided", ".guided-guidance"], ["expert", ".expert-guidance"], ["standard", ""]]) {
            await switcher.getByLabel("Arbeitsansicht").selectOption(choice);
            await apply.focus();
            await apply.press("Enter");
            await page.waitForFunction(mode => document.body.dataset.experience === mode, choice);
            assert.equal(new URL(page.url()).search, "?from=overview");
            assert.equal(await draft.inputValue(), "Synthetischer ungespeicherter Entwurf");
            assert.equal(await apply.evaluate(button => button === document.activeElement), true);
            if (visibleHelp) assert.ok(await page.locator(visibleHelp).isVisible());
        }
        let releasePreference;
        const held = new Promise(resolve => { releasePreference = resolve; });
        const preferenceRoute = new URL(await switcher.getAttribute("action"), origin).href;
        await page.route(preferenceRoute, async route => { await held; await route.continue(); }, { times: 1 });
        const selector = switcher.getByLabel("Arbeitsansicht");
        await selector.selectOption("expert");
        await apply.press("Enter");
        await switcher.getByText("Arbeitsansicht wird gespeichert.").waitFor();
        assert.ok(await selector.isDisabled());
        assert.equal(await apply.getAttribute("aria-disabled"), "true");
        releasePreference();
        await page.waitForFunction(() => document.body.dataset.experience === "expert");
        assert.equal(await selector.inputValue(), "expert");
        await page.reload();
        assert.equal(await page.locator("body").getAttribute("data-experience"), "expert");
        await nav.getByRole("link", { name: "Stammdaten" }).click();
        await page.getByRole("heading", { name: "Mitglieder", exact: true }).waitFor();
        await page.setViewportSize({ width: 390, height: 844 });
        await page.waitForFunction(() => innerWidth === 390);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        assert.ok(await page.evaluate(() => innerWidth === 390 && document.documentElement.scrollWidth <= innerWidth));
        if (process.env.SCREENSHOT_DIR) {
            await page.screenshot({ path: path.join(process.env.SCREENSHOT_DIR, "preview-mobile.png"), fullPage: true });
        }
        await nav.getByRole("link", { name: "Einstellungen" }).click();
        await page.getByRole("heading", { name: "Einstellungen", exact: true }).waitFor();
        assert.equal(await page.getByRole("link", { name: "Druckvorlagen" }).getAttribute("href"), "/print-templates/");
        await nav.getByRole("link", { name: "Eingang und Prüfung" }).click();
        await page.getByRole("heading", { name: "Prüfwarteschlange" }).waitFor();
        await page.getByRole("navigation", { name: "In diesem Bereich" }).getByRole("link", { name: "Indizierung" }).click();
        await page.getByRole("heading", { name: "Indizierung", exact: true }).waitFor();
        assert.equal(await nav.locator('[aria-current="true"]').innerText(), "Eingang und Prüfung");
        await page.getByRole("button", { name: "Abmelden" }).click();
        await page.getByText("Sie wurden abgemeldet.").waitFor();
        await page.goto(origin);
        assert.equal(new URL(page.url()).pathname, "/login/");
        assert.ok(styles.length > 0 && styles.every(status => status === 200));
        assert.deepEqual(external, []);
    } finally {
        await browser.close();
    }
}

smoke(new URL(process.argv[2]).origin).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
