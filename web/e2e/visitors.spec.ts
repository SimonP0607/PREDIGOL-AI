/**
 * Who opens a page of the product without having been in on that browser (UX-619): the sign-in comes at once, before the page they asked for,
 * and they come back to it after signing in. Somebody signed in whose browser forgot so (Safari empties what a page keeps
 * after a week away) goes through it without noticing.
 */
import { expect, test } from "@playwright/test";
import { statePath } from "./accounts";
import { L, assertClean, watch } from "./support";

const BASE = process.env["E2E_BASE_URL"] ?? "http://127.0.0.1:5173";

test("a visitor goes to the sign-in at once, and the page asked for waits for them", async ({
  browser,
}) => {
  const context = await browser.newContext({ locale: "es-CO" });
  const page = await context.newPage();
  const w = watch(page, { expect401: true });
  await page.goto("/matches?day=2026-01-02");
  await expect(page).toHaveURL(`${BASE}/login?next=%2Fmatches%3Fday%3D2026-01-02`);
  await expect(page.locator('input[name="email"]')).toBeVisible();
  await expect(page.getByTestId("sign-in-frame")).toHaveCount(0);
  // the first screen, and no «back» to a page that only sends them here (the bare address is the public page: landing.spec.ts)
  await page.goto("/home");
  await expect(page).toHaveURL(`${BASE}/login?next=%2Fhome`);
  await expect(page.getByRole("heading", { name: L.es.auth.title })).toBeVisible();
  // what anyone may read stays where it is
  await page.goto("/legal/privacy");
  await expect(page).toHaveURL(`${BASE}/legal/privacy`);
  await expect(page.locator("main h1").first()).toBeVisible();
  await assertClean(page, w);
  await context.close();
});

test("somebody signed in whose browser forgot it reaches the page they opened", async ({
  browser,
}) => {
  const context = await browser.newContext({ locale: "es-CO", storageState: statePath("user") });
  await context.addInitScript(() => {
    // the first document of this visit only: what the app writes after that stays
    if (!window.sessionStorage.getItem("e2e.forgotten")) {
      window.localStorage.removeItem("predigol.reader");
      window.sessionStorage.setItem("e2e.forgotten", "1");
    }
  });
  const page = await context.newPage();
  await page.goto("/matches");
  await expect(page).toHaveURL(`${BASE}/matches`);
  await expect(page.locator("main h1").first()).toBeVisible();
  expect(await page.evaluate(() => window.localStorage.getItem("predigol.reader"))).toBe("1");
  await context.close();
});
