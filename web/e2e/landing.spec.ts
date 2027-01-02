/**
 * The public page at «/» (UX-624): what somebody without an account sees. The server writes it whole, so it needs no program to be read,
 * asks the API nothing and sets no cookie; a reader never meets it, unless they ask for it from the sign-in.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { statePath } from "./accounts";
import { L } from "./support";

const BASE = process.env["E2E_BASE_URL"] ?? "http://127.0.0.1:5173";
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"];

/** Every address the page asks for, and every complaint of the browser. */
function listen(page: Page) {
  const asked: string[] = [];
  const wrong: string[] = [];
  page.on("request", (r) => asked.push(r.url()));
  page.on("console", (m) => m.type() === "error" && wrong.push(m.text()));
  page.on("pageerror", (e) => wrong.push(String(e)));
  page.on("response", (r) => r.status() >= 400 && wrong.push(`${r.status()} ${r.url()}`));
  return { asked, wrong };
}

for (const [locale, h1, start] of [
  ["es-CO", "Entiende el partido antes de que empiece", "Empezar gratis"],
  ["en-GB", "Understand the match before it starts", "Start for free"],
] as const) {
  test(`a visitor finds the public page, in ${locale}, and asks nobody anything`, async ({
    browser,
  }) => {
    const context = await browser.newContext({ locale });
    const page = await context.newPage();
    const { asked, wrong } = listen(page);
    await page.goto("/");
    await expect(page).toHaveURL(`${BASE}/`);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(h1);
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await page.waitForLoadState("networkidle");
    expect(asked.filter((url) => !url.startsWith(BASE))).toEqual([]);
    expect(asked.filter((url) => url.includes("/api/"))).toEqual([]);
    expect(wrong).toEqual([]);
    expect(await context.cookies()).toEqual([]);
    const axe = await new AxeBuilder({ page }).withTags(WCAG).analyze();
    expect(axe.violations.map((v) => v.id)).toEqual([]);
    await page.getByRole("link", { name: start }).first().click();
    await expect(page).toHaveURL(`${BASE}/register`);
    await context.close();
  });
}

test("whoever reads on finds the page that follows already here (UX-647)", async ({ browser }) => {
  const parts = (asked: string[]) => asked.filter((u) => /\/assets\/.+\.js$/.test(u)).length;
  const context = await browser.newContext({ locale: "es-CO", serviceWorkers: "block" });
  const page = await context.newPage();
  const { asked, wrong } = listen(page);
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  // nothing of the product until they move the page
  expect(parts(asked)).toBe(0);
  await page.mouse.wheel(0, 300);
  await expect.poll(() => parts(asked)).toBeGreaterThan(5);
  await page.waitForLoadState("networkidle");
  expect(asked.filter((url) => url.includes("/api/"))).toEqual([]);
  expect(wrong).toEqual([]);
  await context.close();

  // with data saving, nothing comes before it is asked for
  const saver = await browser.newContext({ locale: "es-CO", serviceWorkers: "block" });
  await saver.addInitScript(() =>
    Object.defineProperty(navigator, "connection", { value: { saveData: true } }),
  );
  const sparing = await saver.newPage();
  const heard = listen(sparing);
  await sparing.goto("/");
  await sparing.mouse.wheel(0, 300);
  await sparing.waitForTimeout(1_500);
  expect(parts(heard.asked)).toBe(0);
  await saver.close();
});

test("it fits from 320 px up, and a finger reaches its links", async ({ browser }) => {
  for (const width of [320, 390, 768, 1024, 1440]) {
    const context = await browser.newContext({
      locale: "es-CO",
      viewport: { width, height: 844 },
      reducedMotion: "reduce",
    });
    const page = await context.newPage();
    await page.goto("/");
    const said = await page.evaluate(() => ({
      beyond: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      small: [
        ...document.querySelectorAll<HTMLElement>("a.button, .tongue, summary, .choose label"),
      ]
        .filter((e) => e.offsetParent !== null && e.getBoundingClientRect().height < 44)
        .map((e) => e.textContent?.trim()),
    }));
    expect(said, `${width}`).toEqual({ beyond: 0, small: [] });
    await context.close();
  }
});

test("the lights answer: another range, another count", async ({ browser }) => {
  const context = await browser.newContext({ locale: "es-CO" });
  const page = await context.newPage();
  await page.goto("/");
  const lit = () => page.locator("[data-n].on").count();
  expect(await lit()).toBe(64);
  const choice = page.locator('input[value="35"]');
  await choice.focus();
  await choice.press("Space");
  const happened = Number(await choice.getAttribute("data-happened"));
  await expect.poll(lit).toBe(happened);
  await context.close();
});

test("a reader goes on to Inicio, and may still ask to see it", async ({ browser }) => {
  const context = await browser.newContext({ locale: "es-CO", storageState: statePath("user") });
  const page = await context.newPage();
  await page.goto("/");
  await expect(page).toHaveURL(`${BASE}/home`);
  await page.goto("/?ver");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Entiende el partido antes de que empiece",
  );
  await context.close();
});

test("the sign-in tells what PrediGol is, and where to ask for an account", async ({ browser }) => {
  const context = await browser.newContext({ locale: "es-CO" });
  const page = await context.newPage();
  await page.goto("/login");
  await expect(page.getByTestId("signup-link")).toHaveAttribute("href", "/register");
  await page.getByTestId("what-is-predigol").click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Entiende el partido antes de que empiece",
  );
  await page.getByRole("link", { name: "Entrar" }).first().click();
  await expect(page.getByRole("heading", { name: L.es.auth.title })).toBeVisible();
  await context.close();
});
