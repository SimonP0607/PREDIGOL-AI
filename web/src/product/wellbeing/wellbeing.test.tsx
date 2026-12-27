/// <reference types="bun" />
/**
 * «Solo fútbol» and the pause (plan PM, PM-14-07): outside a signed-in reader who chose it, nothing changes; for one who did, every
 * address that is a price leaves the bars and no price is drawn.
 */
import { describe, expect, test } from "bun:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { renderToStaticMarkup } from "react-dom/server";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { setLocale } from "@/lib/i18n";
import { OddsPill } from "@/product/shared/Bits";
import { WellbeingSettings } from "@/product/profile/WellbeingSettings";
import { BottomBar } from "@/components/layout/Bars";
import {
  barNav,
  deskExtras,
  destinationOf,
  isPriceAddress,
  moreItems,
  NAV_V1,
  PRICE_ADDRESSES,
  type NavFlags,
} from "@/components/layout/nav";
import { WellbeingPage } from "./WellbeingPage";

setLocale("es");
const QUIET: NavFlags = { ...NAV_V1, noPrices: true };
const V2: NavFlags = { v2: true, news: true, profiles: true };
const V2_QUIET: NavFlags = { ...V2, noPrices: true };

const addresses = (items: readonly { to: string }[]) => items.map((i) => i.to);

async function drawn(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

describe("the bars of a reader who sees no price", () => {
  test("the addresses that are a price are known", () => {
    for (const a of PRICE_ADDRESSES) expect(isPriceAddress(a)).toBe(true);
    expect(isPriceAddress("/odds/12")).toBe(true);
    expect(isPriceAddress("/picks/")).toBe(true);
    for (const a of ["/home", "/matches", "/matches/7", "/news", "/profile", "/help", "/oddsy"])
      expect(isPriceAddress(a)).toBe(false);
  });

  test("with the choice off the bars are what they always were", () => {
    expect(addresses(barNav(NAV_V1))).toContain("/picks");
    expect(addresses(barNav(V2))).toContain("/picks");
    expect(addresses(moreItems(true, true, NAV_V1))).toContain("/odds");
    expect(deskExtras(NAV_V1).map((x) => x.item.to)).toContain("/odds");
  });

  test.each([
    ["the bar of always", QUIET],
    ["the unified bar", V2_QUIET],
  ])("%s holds no address that is a price", (_name, flags) => {
    for (const list of [
      addresses(barNav(flags)),
      addresses(moreItems(true, true, flags)),
      deskExtras(flags).map((x) => x.item.to),
    ]) {
      expect(list.filter((to) => isPriceAddress(to))).toEqual([]);
    }
    expect(addresses(barNav(flags))).toContain("/matches");
    expect(addresses(moreItems(true, true, flags))).toContain("/profile");
  });

  test("Equipos takes the place Picks leaves, so the phone's bar has no hole and says it once (UX-455)", async () => {
    expect(addresses(barNav(V2_QUIET))).toEqual(["/home", "/matches", "/news", "/teams"]);
    expect(deskExtras(V2_QUIET).map((x) => x.item.to)).not.toContain("/teams");
    expect(addresses(moreItems(true, true, V2_QUIET))).not.toContain("/teams");
    expect(destinationOf("/players/4168", V2_QUIET)).toBe("/teams");
    // for everyone else Equipos stays where it was
    expect(addresses(barNav(V2))).toEqual(["/home", "/matches", "/news", "/picks"]);
    expect(deskExtras(V2).map((x) => x.item.to)).toContain("/teams");
    expect(addresses(moreItems(true, true, V2))).toContain("/teams");
    expect(destinationOf("/players/4168", V2)).toBe("more");
    // and with nothing to take its place the cells left share the whole bar
    const cells = async (flags: NavFlags) =>
      (
        await drawn(<BottomBar pathname="/home" moreOpen={false} onMore={() => {}} flags={flags} />)
      ).match(/<li>/g)?.length;
    expect(await cells(V2_QUIET)).toBe(5);
    expect(await cells({ ...V2_QUIET, profiles: false })).toBe(4);
    expect(await cells(QUIET)).toBe(3);
  });
});

describe("what is drawn", () => {
  test("a price is drawn outside the choice (a component alone, nothing chosen)", () => {
    expect(renderToStaticMarkup(<OddsPill odds="2.10" />)).toContain("2");
  });

  test("the settings draw nothing while the owner has not opened the choice", () => {
    expect(renderToStaticMarkup(<WellbeingSettings />)).toBe("");
  });

  test("a running pause is only offered what makes it longer", async () => {
    const offered = async (left: number | null) => {
      const paused_until =
        left === null ? null : new Date(Date.now() + left * 86_400_000).toISOString();
      const user = { wellbeing: { available: true, active: left !== null, paused_until } };
      const html = await drawn(
        <QueryClientProvider client={new QueryClient()}>
          <AuthContextForTests.Provider value={{ user } as never}>
            <WellbeingSettings />
          </AuthContextForTests.Provider>
        </QueryClientProvider>,
      );
      // where to ask for help is one tap away (UX-515)
      expect(html).toContain('href="/legal/responsible-gaming"');
      return [...html.matchAll(/data-testid="wellbeing-pause-(\d+)"/g)].map((m) => Number(m[1]));
    };
    expect(await offered(null)).toEqual([1, 7, 30]);
    expect(await offered(0.5)).toEqual([1, 7, 30]);
    expect(await offered(6.5)).toEqual([7, 30]);
    expect(await offered(29)).toEqual([30]);
  });

  test("the page says why, and where football and the choice are", async () => {
    const html = await drawn(<WellbeingPage />);
    expect(html).toContain('data-testid="wellbeing-page"');
    expect(html).toContain('href="/matches"');
    // to the choice itself, not to the index of the profile (UX-461)
    expect(html).toContain('href="/profile/wellbeing"');
    expect(html.replace(/<[^>]+>/g, " ")).toContain("solo fútbol");
  });
});
