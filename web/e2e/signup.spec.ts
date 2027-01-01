/**
 * Whoever opens their own account (UX-038, UX-631), in the browser against the API: from the sign-in page to the product, on a phone, with the
 * free days the terms promise, and to their first paid month, which the owner approves in the console. It needs the QA stack with the registration open - FBI_SIGNUP=1 and what must stand behind it: the e-mail
 * (E2E_MAIL_SINK), the consent gate final, the membership enforced and the owner's payment details - and is skipped otherwise. The API takes
 * five registrations an hour from one client and keeps the count while it runs: these walks make three.
 */
import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, request, test } from "@playwright/test";
import { statePath } from "./accounts";
import { L, assertClean, getJson, sendJson, settle, watch } from "./support";

const BASE = process.env["E2E_BASE_URL"] ?? "http://127.0.0.1:5173";
const SINK = process.env["E2E_MAIL_SINK"] ?? "";
const t = L.es;
const CHOSEN = "La-final-se-juega-en-mayo"; // gitleaks:allow - the password a made-up QA reader chooses
const DB = (process.env["E2E_DATABASE_URL"] ?? "").replace("postgresql+psycopg", "postgresql");
/** One statement in the QA database, and its first value. */
const sql = (statement: string): string =>
  execFileSync("psql", [DB, "-v", "ON_ERROR_STOP=1", "-qtAc", statement]).toString().trim();
const words = (text: string, count: number) => text.replace("{count}", String(count));

/** The e-mails of this template that went to this address, in order. */
function mails(to: string, template: string): Record<string, string>[] {
  return readdirSync(SINK)
    .filter((f) => f.endsWith(".json"))
    .sort()
    .map((f) => JSON.parse(readFileSync(join(SINK, f), "utf8")) as Record<string, string>)
    .filter((m) => m["to"] === to && m["template"] === template);
}

/** The newest of them, waited for a while. */
async function mail(to: string, template: string): Promise<string> {
  let text = "";
  await expect(async () => {
    const found = mails(to, template).at(-1);
    expect(found, `an e-mail "${template}" to ${to}`).toBeTruthy();
    text = found?.["text"] ?? "";
  }).toPass({ timeout: 60_000, intervals: [500] });
  return text;
}

test.use({ viewport: { width: 320, height: 720 }, hasTouch: true });

test("a person opens their own account: what is left is said, the e-mail confirms it, the free days start and the month they pay comes after them", async ({
  page,
  browser,
}) => {
  const api = await request.newContext({
    baseURL: BASE,
    extraHTTPHeaders: { "x-requested-with": "predigol" },
  });
  const options = await getJson<{ signup: boolean }>(api, "/api/v1/auth/options");
  test.skip(!options.body.signup || !SINK, "the QA API runs with the registration closed");
  const { body: form } = await getJson<{ trial_days: number; purposes: Array<{ kind: string }> }>(
    api,
    "/api/v1/auth/signup/consents?lang=es",
  );
  const email = `e2e.alone.${Date.now()}@predigol.local`;

  await page.goto("/login");
  await page.getByTestId("signup-link").click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.auth.signup.title);
  await expect(page.getByText(words(t.auth.signup.subtitle_other, form.trial_days))).toBeVisible();
  const left = page.getByTestId("signup-missing");
  const boxes = words(t.auth.signup.missingBoxes_other, form.purposes.length);
  await expect(left).toHaveText(`${words(t.auth.signup.missingFields_other, 6)} ${boxes}`);

  await page.getByTestId("signup-first-name").fill("Camila");
  await page.getByTestId("signup-last-name").fill("Rojas");
  // one letter away from a mailbox everybody has: it is asked, and corrected with a tap
  await page.getByTestId("signup-email").fill("camila@gmial.com");
  await page.getByTestId("signup-last-name").focus();
  await page.getByTestId("signup-email-meant").click();
  await expect(page.getByTestId("signup-email")).toHaveValue("camila@gmail.com");
  await expect(page.getByTestId("signup-email-meant")).toHaveCount(0);
  await page.getByTestId("signup-email").fill(email);
  await page.getByTestId("signup-nickname").fill(`Cami ${String(Date.now()).slice(-6)}`);
  for (const field of await page.locator('input[type="password"]').all()) await field.fill(CHOSEN);
  await expect(left).toHaveText(
    `${t.auth.signup.missingNamed.replace("{fields}", t.auth.signup.phone)} ${boxes}`,
  );
  await page.getByTestId("signup-phone").fill("300 123 45 67");
  const submit = page.getByTestId("signup-submit");
  for (const { kind } of form.purposes) {
    await expect(submit).toBeDisabled();
    await page.getByTestId(`signup-consent-${kind}`).click();
  }
  await expect(left).toHaveCount(0);
  for (const id of ["signup-first-name", "signup-email", "signup-phone"])
    await expect(page.getByTestId(id)).toHaveCSS("font-size", "16px");
  await submit.click();
  await expect(page.getByTestId("signup-sent")).toContainText(email);
  await expect(page.getByText(words(t.auth.signup.sentNext_other, form.trial_days))).toBeVisible();

  const link = /\/verify-email#t=[A-Za-z0-9_-]{43}/.exec(await mail(email, "email_verification"));
  expect(link, "the e-mail carries its link").toBeTruthy();
  await page.goto(link?.[0] ?? "/verify-email");
  await page.locator('input[type="password"]').fill(CHOSEN);
  // from here somebody is signed in: until now «who is reading» is refused, as it should
  const w = watch(page);
  await page.getByRole("button", { name: t.auth.verify.submit }).click();
  await page.waitForURL(/\/welcome/);
  await settle(page);
  interface Who {
    id: number;
    membership: {
      state: string;
      kind: string;
      limited: boolean;
      days_left: number;
      ends_at: string;
    };
  }
  const me = await getJson<Who>(page.request, "/api/v1/auth/me");
  expect(me.body.membership).toMatchObject({
    state: "trial",
    limited: false,
    days_left: form.trial_days,
  });
  expect((await getJson(page.request, "/api/v1/home")).status, "everything is open").toBe(200);
  // one e-mail each while the day's e-mails are few: the page itself says until when the free days go
  await page.getByTestId("welcome-skip").click();
  await page.getByTestId("welcome-houses-done").click();
  const ends = new Intl.DateTimeFormat("es-CO", {
    day: "numeric",
    month: "long",
    timeZone: "America/Bogota",
  }).format(new Date(me.body.membership.ends_at));
  await expect(page.getByTestId("welcome-trial")).toContainText(ends);
  expect(mails(email, "welcome"), "the welcome waits for a plan that holds it").toHaveLength(0);

  // they pay on their first day, and say so; the owner sees it in the console, approves it and is told what came of it
  await page.goto("/profile/membership");
  await expect(page.getByTestId("pay-after-trial")).toBeVisible();
  await page.getByTestId("pay-tell-open").click();
  await page.getByTestId("pay-terms").check();
  await page.getByTestId("pay-submit").click();
  await expect(page.getByTestId("pay-waiting")).toBeVisible();
  const desk = await browser.newContext({ baseURL: BASE, storageState: statePath("admin") });
  const queue = await desk.newPage();
  await queue.goto("/admin/payments");
  const card = queue.locator('[data-testid^="payment-request-"]').filter({ hasText: email });
  await card.getByTestId("payment-approve-open").click();
  await card.getByTestId("payment-approve-confirm").click();
  await expect(queue.locator("[data-sonner-toast]")).toContainText("Camila Rojas");
  await expect(card).toHaveCount(0);
  await desk.close();
  const paid = (await getJson<Who>(page.request, "/api/v1/auth/me")).body.membership;
  expect(paid).toMatchObject({ state: "active", kind: "paid", limited: false });
  const month = Date.parse(paid.ends_at) - Date.parse(me.body.membership.ends_at);
  expect(Math.round(month / 86_400_000), "a month after the free days").toBeGreaterThanOrEqual(28);
  await mail(email, "payment_recorded");

  // the same answer to an address that already has an account, which is told by e-mail and no more
  const again = await sendJson(api, "POST", "/api/v1/auth/signup", {
    first_name: "Camila",
    last_name: "Rojas",
    email,
    phone: "300 123 45 67",
    nickname: `Otra ${String(Date.now()).slice(-6)}`,
    password: CHOSEN,
    language: "es",
    timezone: "America/Bogota",
    consents: (
      await getJson<{ purposes: Array<{ kind: string; version: string }> }>(
        api,
        "/api/v1/auth/signup/consents?lang=es",
      )
    ).body.purposes.map(({ kind, version }) => ({ kind, granted: true, version })),
  });
  expect(again.status).toBe(202);
  await mail(email, "account_exists");
  await assertClean(page, w);

  const admin = await request.newContext({ baseURL: BASE, storageState: statePath("admin") });
  await sendJson(admin, "POST", `/api/v1/admin/users/${me.body.id}/anonymise`, { confirm: email });
  await admin.dispose();
  await api.dispose();
});

test("a friend's link to a «polla»: the account is opened from it, and once it is confirmed they are brought back to it (UX-632)", async ({
  page,
}) => {
  const api = await request.newContext({
    baseURL: BASE,
    extraHTTPHeaders: { "x-requested-with": "predigol" },
  });
  const options = await getJson<{ signup: boolean; trial_days: number | null }>(
    api,
    "/api/v1/auth/options",
  );
  test.skip(!options.body.signup || !SINK, "the QA API runs with the registration closed");
  test.skip(
    !DB,
    "no E2E_DATABASE_URL: the seed's competitions are not long enough to make one from the page",
  );
  const code = `e2e${String(Date.now()).slice(-9)}`;
  const pool = sql(
    "INSERT INTO customer.pools (code, name, official, competition_season_id, tournament, since) " +
      `SELECT '${code}', 'La polla de la oficina', true, max(id), '${code}', now() FROM core.competition_seasons RETURNING id`,
  );
  const invite = `/polla/i/${code}`;
  const email = `e2e.friend.${Date.now()}@predigol.local`;

  try {
    // what the chat draws under the link: the invitation's words and its picture, and not the group's name
    const shown = await (await api.get(invite)).text();
    expect(shown).toContain('property="og:title" content="Te invitaron a una polla"');
    expect(shown).toContain("/share-1/polla.jpg");
    expect(shown).not.toContain("La polla de la oficina");
    expect((await api.get("/share-1/polla.jpg")).headers()["content-type"]).toBe("image/jpeg");

    await page.goto(invite);
    await expect(page.getByTestId("pool-invite-page")).toContainText(
      `Los primeros ${options.body.trial_days} días son gratis`,
    );
    await page.getByTestId("pool-register").click();
    await expect(page).toHaveURL(new RegExp(`/register\\?next=${encodeURIComponent(invite)}$`));
    await page.getByTestId("signup-first-name").fill("Andrés");
    await page.getByTestId("signup-last-name").fill("Mejía");
    await page.getByTestId("signup-email").fill(email);
    await page.getByTestId("signup-phone").fill("301 234 56 78");
    await page.getByTestId("signup-nickname").fill(`Andres ${String(Date.now()).slice(-6)}`);
    for (const field of await page.locator('input[type="password"]').all())
      await field.fill(CHOSEN);
    for (const box of await page.locator('[data-testid^="signup-consent-"]').all())
      await box.click();
    await page.getByTestId("signup-submit").click();
    await expect(page.getByTestId("signup-sent")).toContainText(email);
    const link = /\/verify-email#t=[A-Za-z0-9_-]{43}/.exec(await mail(email, "email_verification"));
    await page.goto(link?.[0] ?? "/verify-email");
    await page.locator('input[type="password"]').fill(CHOSEN);
    await page.getByRole("button", { name: t.auth.verify.submit }).click();

    // the welcome keeps it, and after it, there they are: one tap from playing
    await page.waitForURL(/\/welcome/);
    for (const step of ["football", "houses"]) {
      await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", step);
      await page.getByTestId("welcome-skip").click();
    }
    await page.getByTestId("welcome-enter").click();
    await expect(page).toHaveURL(new RegExp(`${invite}$`));
    await page.getByTestId("pool-enter").click();
    await expect(page).toHaveURL(new RegExp(`/polla/${pool}$`));

    const { body: me } = await getJson<{ id: number }>(page.request, "/api/v1/auth/me");
    const admin = await request.newContext({ baseURL: BASE, storageState: statePath("admin") });
    await sendJson(admin, "POST", `/api/v1/admin/users/${me.id}/anonymise`, { confirm: email });
    await admin.dispose();
  } finally {
    sql(`DELETE FROM customer.pools WHERE code = '${code}'`);
  }
  await api.dispose();
});
