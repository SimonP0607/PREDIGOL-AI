/**
 * Perfil (UX-515; plan UX, B1; section 21 and gates G5, G7 and G14), in the browser against the API, on accounts the test makes
 * and deletes at the end:
 *
 * * on a 320 px phone: who the account is, its membership and a row for each of the rest, with the line GET /me/account says, two
 *   taps from «Más»; each opens on its own screen and comes back, 44 px rows, nothing sideways; Ayuda is its page;
 * * by keyboard: Tab reaches each row, Enter opens it;
 * * an address opens its section (an e-mail's /profile#privacy, #membership, #security, the old #language);
 * * at a desk: the sections at the side, each with its own content; the nickname changes and the account says its state in words,
 *   never an internal word;
 * * a sensitive change asks for the current password: a wrong one changes nothing, the right one does.
 */
import { expect, request, test, type APIRequestContext, type Page } from "@playwright/test";
import { statePath } from "./accounts";
import { L, assertClean, getJson, sendJson, settle, skipWelcome, watch } from "./support";

const BASE = process.env["E2E_BASE_URL"] ?? "http://127.0.0.1:5173";
const PASSWORD = "Tardes-de-futbol-en-familia-26"; // gitleaks:allow - a QA account's password, made and deleted here
const RENEWED = "Noches-de-copa-con-amigos-2026"; // gitleaks:allow - its new password in the last test, deleted with it
const PHONE = { width: 320, height: 720 };
const DESK = { width: 1440, height: 900 };
const t = L.es;
const c = t.profile.centre;
/** The sections with a screen of their own; the account and the membership have a card each on the index. */
const BLOCKS = [
  "account",
  "membership",
  "football",
  "notifications",
  "region",
  "wellbeing",
  "privacy",
] as const;
/** The rows of the list. */
const ROWS = ["football", "notifications", "region", "wellbeing", "privacy", "help"] as const;
/** What each section shows once it is open. */
const CONTENT: Record<(typeof BLOCKS)[number], string> = {
  account: "account-panel",
  membership: "membership-card",
  football: "football-panel",
  notifications: "notifications",
  region: "region-panel",
  wellbeing: "wellbeing-settings",
  privacy: "privacy-export",
};
const INTERNAL = /ROLE_|\bUSER\b|SUPER_ADMIN|SHADOW|QUALIFIED|\bshadow\b|\bqualified\b/;

interface Summary {
  account: { display_name: string };
  security: { sessions: number };
  membership: { state: string } | null;
}

async function owner(): Promise<APIRequestContext> {
  return request.newContext({ baseURL: BASE, storageState: statePath("admin") });
}

/** A reader of the test's own, made by the owner (its trial starts with it, as the console does). */
async function account(
  admin: APIRequestContext,
  kind: string,
): Promise<{ id: number; email: string }> {
  // never «profile.…» in an address: the page shows it, and that reads as an untranslated key to the leak check
  const email = `e2e.centre.${kind}.${Date.now()}@predigol.local`;
  const created = await sendJson<{ data: { id: number } }>(admin, "POST", "/api/v1/admin/users", {
    email,
    password: PASSWORD,
    role: "USER",
    language: "es",
    timezone: "America/Bogota",
    must_change_password: false,
  });
  expect(created.status, "the owner creates the test's account").toBe(201);
  return { id: created.body.data.id, email };
}

async function remove(admin: APIRequestContext, id: number, email: string): Promise<void> {
  const r = await sendJson(admin, "POST", `/api/v1/admin/users/${id}/anonymise`, {
    confirm: email,
  });
  expect([200, 409], `the test's account ${id} is deleted`).toContain(r.status);
}

async function signIn(page: Page, email: string, password = PASSWORD): Promise<void> {
  await page.goto("/login");
  await page.locator('input[name="email"]').fill(email);
  await page.locator('input[name="password"]').fill(password);
  await page.getByTestId("login-submit").click();
  await expect(page).not.toHaveURL(/\/login/);
  await skipWelcome(page.request);
  await page.goto("/home");
  const gate = page.getByTestId("consent-gate");
  // the consents first when QA's gate is on (drafts), else straight into the product
  await expect(gate.or(page.getByTestId("home-page"))).toBeVisible({ timeout: 30_000 });
  if (await gate.isVisible()) {
    for (const kind of ["terms", "privacy", "age_18", "risk_notice"])
      await gate.getByTestId(`consent-${kind}`).check();
    await gate.getByTestId("consent-submit").click();
    await expect(gate).toHaveCount(0);
  }
}

async function fits(page: Page, where: string): Promise<void> {
  const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(over, `${where}: nothing sideways`).toBeLessThanOrEqual(1);
}

test("on a 320 px phone: the account, its membership and a row for each of the rest with its line, two taps from «Más», and each opens on its own screen", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const admin = await owner();
  const { id, email } = await account(admin, "phone");
  try {
    await page.setViewportSize(PHONE);
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await page.getByTestId("tab-more").click();
    await page.getByTestId("more-sheet").getByTestId("more-profile").click();
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.getByTestId("account-centre")).toBeVisible();
    const summary = await getJson<Summary>(page.request, "/api/v1/me/account");
    expect(summary.status).toBe(200);
    for (const key of ROWS) {
      await expect(page.getByTestId(`profile-block-${key}`), `${key}: a row`).toHaveAttribute(
        "data-open",
        "false",
      );
      await expect(page.getByTestId(`profile-summary-${key}`)).not.toHaveText("");
    }
    for (const key of BLOCKS) {
      await expect(
        page.getByTestId(CONTENT[key]),
        `${key}: nothing of it mounted on the index`,
      ).toHaveCount(0);
      const head = page.getByTestId(`profile-toggle-${key}`);
      expect(
        (await head.boundingBox())?.height ?? 0,
        `${key}: a finger's reach`,
      ).toBeGreaterThanOrEqual(44);
    }
    await expect(page.getByTestId("profile-identity")).toContainText(
      summary.body.account.display_name,
    );
    await expect(page.getByTestId("profile-summary-membership")).toContainText(
      "En prueba hasta el",
    );
    await expect(page.getByTestId("profile-summary-region")).toContainText("Español");
    await fits(page, "the index");
    for (const key of BLOCKS) {
      // decision 7: a section is a screen of its own, with its address and the way back to the index
      await page.getByTestId(`profile-toggle-${key}`).click();
      await expect(page).toHaveURL(new RegExp(`/profile/${key}$`));
      await expect(page.getByTestId(`profile-block-${key}`)).toHaveAttribute("data-open", "true");
      await expect(page.getByTestId(CONTENT[key]).first(), `${key}: its content`).toBeVisible();
      await settle(page);
      await fits(page, `${key} open`);
      await page.getByTestId("profile-back").click();
      await expect(page).toHaveURL(/\/profile$/);
      await expect(page.getByTestId(CONTENT[key])).toHaveCount(0);
    }
    // Ayuda has no screen in between: its row opens the page
    await page.getByTestId("profile-toggle-help").click();
    await expect(page).toHaveURL(/\/help$/);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("by keyboard: Tab reaches each row, Enter opens its screen and the way back", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const admin = await owner();
  const { id, email } = await account(admin, "keys");
  try {
    await page.setViewportSize({ width: 390, height: 844 });
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await page.goto("/profile");
    const first = page.getByTestId("profile-toggle-account");
    await first.focus();
    // the next stop is the next section's row
    await page.keyboard.press("Tab");
    await expect(page.getByTestId("profile-toggle-membership")).toBeFocused();
    await page.keyboard.press("Shift+Tab");
    await expect(first).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/profile\/account$/);
    await expect(page.getByTestId("alias-input")).toBeVisible();
    // and back to the index by keyboard
    await page.getByTestId("profile-back").focus();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/profile$/);
    await page.getByTestId("profile-toggle-football").focus();
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("football-panel")).toBeVisible();
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("an old address opens its section's screen: an e-mail's /profile#privacy, #membership, #security and the old #language", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const admin = await owner();
  const { id, email } = await account(admin, "anchor");
  try {
    await page.setViewportSize({ width: 390, height: 844 });
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    for (const [hash, key] of [
      ["privacy", "privacy"],
      ["membership", "membership"],
      ["security", "account"],
      ["sessions", "account"],
      ["language", "region"],
    ] as const) {
      // from another page, as a link in an e-mail or in Inicio arrives (a fresh profile each time)
      await page.goto("/home");
      await page.goto(`/profile#${hash}`);
      const block = page.getByTestId(`profile-block-${key}`);
      await expect(block, `#${hash} opens ${key}`).toHaveAttribute("data-open", "true");
      await expect(page.getByTestId(CONTENT[key]).first()).toBeVisible();
      await expect(block).toBeInViewport();
      await expect(page, `#${hash} is sent to the section's own address`).toHaveURL(
        new RegExp(`/profile/${key}(#${hash})?$`),
      );
      // a place inside the section is brought into view
      if (hash !== key) await expect(page.locator(`#${hash}`)).toBeInViewport();
    }
    // «Seguridad» and «Ayuda» were sections: their addresses still lead to what they held
    await page.goto("/profile/security");
    await expect(page).toHaveURL(/\/profile\/account#security$/);
    await expect(page.locator("#security")).toBeInViewport();
    await page.goto("/profile/help");
    await expect(page).toHaveURL(/\/help$/);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("at a desk: each section on its screen with its content, the alias changes and the state is said in words, never an internal word", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "desk");
  try {
    await page.setViewportSize(DESK);
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    for (const key of BLOCKS) {
      await page.goto(`/profile/${key}`);
      await expect(page.getByTestId(`profile-block-${key}`)).toHaveAttribute("data-open", "true");
      await expect(page.getByTestId(CONTENT[key]).first()).toBeVisible();
      await settle(page);
      // the sections at the side, the open one marked: from one to another without going back
      await expect(page.getByTestId("profile-side").locator('[aria-current="page"]')).toHaveCount(
        1,
      );
      const text = await page.locator("main").innerText();
      expect(text, `${key}: no internal word`).not.toMatch(INTERNAL);
    }
    await page
      .getByTestId("profile-side")
      .getByRole("link", { name: t.profile.account, exact: true })
      .click();
    await expect(page).toHaveURL(/\/profile\/account$/);
    await expect(page.getByTestId("account-email-shown")).toHaveText(email);
    await expect(page.getByTestId("account-since")).toHaveText(/^\d{1,2} \p{L}+ \d{4}$/u);
    // the alias: never empty, saved, kept
    const input = page.getByTestId("alias-input");
    await input.fill("   ");
    await expect(page.getByTestId("alias-save")).toBeDisabled();
    await expect(page.locator("#alias-help")).toHaveText(c.alias.empty);
    await input.fill("Hincha de prueba");
    await page.getByTestId("alias-save").click();
    await expect(page.getByTestId("alias-message")).toHaveText(c.alias.saved);
    await page.reload();
    await expect(page.getByTestId("alias-input")).toHaveValue("Hincha de prueba");
    const after = await getJson<Summary>(page.request, "/api/v1/me/account");
    expect(after.body.account.display_name).toBe("Hincha de prueba");
    // the index says it, with the account's state
    await page.goto("/profile");
    await expect(page.getByTestId("profile-identity")).toContainText("Hincha de prueba");
    await expect(page.getByTestId("profile-summary-membership")).toContainText(
      "En prueba hasta el",
    );
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("a sensitive change asks for the current password: a wrong one changes nothing, the right one does", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const admin = await owner();
  const { id, email } = await account(admin, "password");
  try {
    await page.setViewportSize(DESK);
    // 401/403: the wrong current password is refused, as it should be
    const w = watch(page, { expect401: true, expectStatus: [403, 422] });
    await signIn(page, email);
    await page.goto("/profile#security");
    // the form comes when it is asked for (UX-515): the current one, the new one with its meter, and again
    await page.getByTestId("password-open").click();
    const form = page.getByTestId("password-form");
    const change = async (current: string) => {
      await form.getByTestId("password-current").fill(current);
      await form.getByTestId("new-password").fill(RENEWED);
      await form.getByTestId("new-password-repeat").fill(RENEWED);
      await form.getByTestId("password-save").click();
    };
    await form.getByTestId("password-current").fill("No-es-la-clave-actual-2026");
    await form.getByTestId("new-password").fill("corta");
    await expect(form.getByTestId("password-save"), "the rule first").toBeDisabled();
    await change("No-es-la-clave-actual-2026");
    await expect(form.getByRole("alert")).toBeVisible();
    const api = await request.newContext({
      baseURL: BASE,
      extraHTTPHeaders: { "x-requested-with": "predigol" },
    });
    expect(
      (await api.post("/api/v1/auth/login", { data: { email, password: PASSWORD } })).status(),
      "the old password still works after a refused change",
    ).toBe(200);
    await change(PASSWORD);
    await expect(page.getByTestId("password-message")).toHaveText(t.profile.passwordChanged);
    await expect(form).toHaveCount(0);
    expect(
      (await api.post("/api/v1/auth/login", { data: { email, password: RENEWED } })).status(),
    ).toBe(200);
    await api.dispose();
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});
