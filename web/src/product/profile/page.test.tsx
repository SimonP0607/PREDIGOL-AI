/// <reference types="bun" />
/** Perfil as a page (UX-515; sheet U01): who the account is, its membership and one list with the rest. */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { renderToStaticMarkup } from "react-dom/server";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import type { AccountSummary } from "@/lib/api/v1/types_account";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { setLocale } from "@/lib/i18n";
import { identityInitials, maskedEmail, ProfileIndexPage } from "./ProfilePage";

afterAll(() => setLocale("es"));

const MEMBERSHIP: MembershipSummary = {
  state: "active",
  kind: "paid",
  ends_at: "2027-01-16T17:00:00Z",
  grace_until: "2027-01-19T17:00:00Z",
  days_left: 21,
  limited: false,
  will_not_renew: false,
};
const SUMMARY: AccountSummary = {
  account: {
    display_name: "Luisa Restrepo",
    email: "luisa@example.org",
    created_at: "2026-10-26T15:00:00Z",
    admin: false,
  },
  region: { language: "es", timezone: "America/Bogota" },
  football: { leagues: 2, teams: 3, suggested: false },
  notifications: { email_on: 6, email_total: 6, email_status: "ok", sending: false },
  privacy: { consents_due: [], consents_at: null, open_requests: 0, next_deadline: null },
  security: { mfa_enabled: false, sessions: 1, last_sign_in_at: null, password_changed_at: null },
  membership: MEMBERSHIP,
  help: { waiting: 0, answered: 0, whatsapp: false, support: true },
};

async function drawn(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/profile"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

function index(
  membership: MembershipSummary | null = MEMBERSHIP,
  summary: AccountSummary | null = SUMMARY,
  wellbeing: object | null = {
    available: true,
    mode: "all",
    paused_until: null,
    active: false,
  },
): Promise<string> {
  const qc = new QueryClient();
  if (summary) qc.setQueryData(["me", "account"], summary);
  const user = {
    display_name: "Luisa Restrepo",
    email: "luisa@example.org",
    role: "USER",
    membership,
    wellbeing,
  };
  return drawn(
    <QueryClientProvider client={qc}>
      <AuthContextForTests.Provider value={{ user } as never}>
        <ProfileIndexPage />
      </AuthContextForTests.Provider>
    </QueryClientProvider>,
  );
}

const addresses = (html: string) => [...html.matchAll(/<a [^>]*href="([^"]+)"/g)].map((m) => m[1]);

describe("the index", () => {
  test("the account first, its membership, then the rest in one list; Ayuda goes straight to its page", async () => {
    setLocale("es");
    const html = await index();
    expect(addresses(html)).toEqual([
      "/profile/account",
      "/profile/membership",
      "/profile/football",
      "/profile/notifications",
      "/profile/region",
      "/profile/wellbeing",
      "/profile/privacy",
      "/help",
    ]);
    expect(html).toContain("Luisa Restrepo");
    // over someone's shoulder: never the whole address
    expect(html).toContain("l•••••@example.org");
    expect(html).not.toContain("luisa@example.org");
    expect(html).toContain("3 equipos · 2 ligas");
  });

  test("a membership that runs says until when and how long is left; one that asks for something, its button", async () => {
    setLocale("es");
    const runs = await index();
    expect(runs).toContain("21 días");
    expect(runs).not.toContain(">Renovar<");
    const ended = await index({ ...MEMBERSHIP, state: "expired", days_left: 0, limited: true });
    expect(ended).toContain(">Renovar<");
    const first = await index({
      ...MEMBERSHIP,
      state: "none",
      ends_at: null,
      days_left: null,
      limited: true,
    });
    expect(first).toContain(">Activar<");
  });

  test("what does not exist for the account is not listed: the owner has no membership, and «Solo fútbol» comes with its switch", async () => {
    setLocale("es");
    const html = await index(null, SUMMARY, null);
    expect(addresses(html)).not.toContain("/profile/membership");
    expect(addresses(html)).not.toContain("/profile/wellbeing");
  });

  test("while the lines are read each keeps its place, and no line is made up", async () => {
    setLocale("es");
    const html = await index(MEMBERSHIP, null);
    expect(addresses(html)).toHaveLength(8);
    expect(html).not.toContain("profile-summary-football");
  });
});

describe("the account's badge", () => {
  test("two initials and an address with its middle hidden", () => {
    expect(identityInitials("Luisa Restrepo")).toBe("LR");
    expect(identityInitials("luisa")).toBe("LU");
    expect(identityInitials("  ")).toBe("?");
    expect(maskedEmail("luisa@example.org")).toBe("l•••••@example.org");
    expect(maskedEmail("sin-arroba")).toBe("sin-arroba");
  });
});
