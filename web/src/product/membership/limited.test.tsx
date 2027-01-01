/// <reference types="bun" />
/**
 * What a limited account sees instead of a page (plan UX, A8): an ended membership, free days that ended (UX-631), a suspended account, and
 * one that was never given a period.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { setLocale } from "@/lib/i18n";
import { LimitedAccess } from "./LimitedAccess";

afterAll(() => setLocale("es"));

async function routed(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

function summary(
  state: MembershipSummary["state"],
  kind: MembershipSummary["kind"] = null,
): MembershipSummary {
  return {
    state,
    kind,
    limited: true,
    enforced: true,
    ends_at: null,
    grace_until: null,
    days_left: null,
    will_not_renew: false,
  } as unknown as MembershipSummary;
}

describe("the limited screen says why", () => {
  test.each([
    ["none", null, "Tu cuenta está creada", "paga tu primer mes y avísanos"],
    ["expired", "paid", "Tu membresía terminó", "Renuévala y vuelves a ver todo"],
    ["expired", "trial", "Tu prueba gratis terminó", "Paga tu primer mes y vuelves a ver todo"],
    ["suspended", "paid", "Tu cuenta está suspendida", "Escríbenos"],
  ] as const)("%s, %s", async (state, kind, title, body) => {
    setLocale("es");
    const html = await routed(<LimitedAccess membership={summary(state, kind)} />);
    expect(html).toContain(`data-state="${state}"`);
    expect(html).toContain(title);
    expect(html).toContain(body);
  });

  test("an account without a period promises no renewal and still opens its data", async () => {
    setLocale("es");
    const html = await routed(<LimitedAccess membership={summary("none")} />);
    expect(html).not.toContain("renov");
    for (const id of ["limited-profile", "limited-my-picks", "limited-export", "limited-help"]) {
      expect(html).toContain(id);
    }
  });

  test("in English", async () => {
    setLocale("en");
    const html = await routed(<LimitedAccess membership={summary("none")} />);
    expect(html).toContain("Your account is created");
  });
});
