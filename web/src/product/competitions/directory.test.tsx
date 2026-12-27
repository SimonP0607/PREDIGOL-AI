/// <reference types="bun" />
/**
 * Plan PM, PM-09-05 (UX-179, UX-511; lámina I08): the directory of competitions, in the order a reader looks for them - the ones he follows,
 * the ones that play today and every one by region and country, folded -, with a search by name or country (without accents). A row
 * leads to the competition's page, or to its matches while that page is closed. How much data each one brings is not said.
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
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { setLocale } from "@/lib/i18n";
import type { CompetitionSummary } from "@/lib/api/v1/types";
import { DirectoryView, TODAY_SHOWN } from "./DirectoryPage";
import { byRegion, directoryEntries, firstBlocks, searchEntries } from "./directory";
import { regionOf } from "./region";

afterAll(() => setLocale("es"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/competitions"] }),
  });
  await router.load();
  return renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <AuthContextForTests.Provider value={{ user: null } as never}>
        <RouterProvider router={router} />
      </AuthContextForTests.Provider>
    </QueryClientProvider>,
  );
}

function cat(
  id: number,
  provider_league_id: number,
  name: string,
  country: string | null,
  code: string | null,
  over: Partial<CompetitionSummary> = {},
): CompetitionSummary {
  return {
    id,
    provider_league_id,
    name,
    country,
    type: "league",
    competition_type: "domestic_league",
    tier: 1,
    is_tracked: true,
    seasons: 1,
    current_season: 2026,
    fixtures: 10,
    teams: 10,
    country_code: code,
    ...over,
  };
}

const CATALOGUE = [
  cat(9, 98, "J1 League", "Japan", "JP"),
  cat(1, 239, "Primera A", "Colombia", "CO", { today: 2 }),
  cat(2, 240, "Primera B", "Colombia", "CO"),
  cat(3, 241, "Copa Colombia", "Colombia", "CO", { type: "cup" }),
  cat(4, 39, "Premier League", "England", "GB-ENG", { today: 7 }),
  cat(5, 41, "League One", "England", "GB-ENG", { today: 12 }),
  cat(6, 1, "World Cup", "World", null, { type: "cup" }),
  cat(7, 200, "Botola Pro", "Morocco", "MA"),
  cat(8, 219, "2. Liga", "Austria", "AT"),
  // nobody follows it, and one that has no match yet
  cat(10, 999, "Liga sin seguir", "Spain", "ES", { is_tracked: false }),
  cat(11, 998, "Liga vacía", "Spain", "ES", { fixtures: 0 }),
];
const ENTRIES = directoryEntries(CATALOGUE);
const EN = (e: { country: string | null }) => e.country ?? "Internacional";

describe("the directory's model", () => {
  test("regions by the country's confederation; international on its own", () => {
    expect(regionOf("Colombia", "CO")).toBe("sudamerica");
    expect(regionOf("England", "GB-ENG")).toBe("europa");
    expect(regionOf("Kazakhstan", "KZ")).toBe("europa");
    expect(regionOf("Australia", "AU")).toBe("asia");
    expect(regionOf("World", null)).toBe("internacional");
    expect(regionOf("Atlantis", "QQ")).toBe("otras");
    // stored without its code (46 of the 200 followed ones on 21-dic, all under «Otras»): by its English name (UX-351)
    expect(regionOf("Panama", null)).toBe("norte");
    expect(regionOf("Scotland", null)).toBe("europa");
    expect(regionOf("United-Arab-Emirates", "")).toBe("asia");
    // and never by a code ISO withdrew: «Serbia» was YU, «France» FX (UX-548)
    for (const european of ["Serbia", "France", "Russia"])
      expect(regionOf(european, null)).toBe("europa");
    expect(regionOf("Benin", null)).toBe("africa");
    expect(regionOf("Myanmar", null)).toBe("asia");
    expect(regionOf("Atlantis", null)).toBe("otras");
  });

  test("the followed ones with matches, in the owner's order, the same as in Partidos", () => {
    expect(ENTRIES.map((e) => e.id).slice(0, 4)).toEqual([6, 1, 3, 4]);
    expect(ENTRIES.map((e) => e.id)).not.toContain(10);
    expect(ENTRIES.map((e) => e.id)).not.toContain(11);
    expect(ENTRIES.find((e) => e.id === 6)?.country).toBeNull();
  });

  test("the reader's own first, in his order; then the others that play today", () => {
    const { mine, today } = firstBlocks(ENTRIES, [9, 1, 777]);
    expect(mine.map((e) => e.id)).toEqual([9, 1]);
    // Primera A plays too, but it is already his
    expect(today.map((e) => e.id)).toEqual([4, 5]);
    expect(firstBlocks(ENTRIES, []).today.map((e) => e.id)).toEqual([1, 4, 5]);
  });

  test("by region and country: the countries of the owner's order first; the international ones without a country", () => {
    const groups = byRegion(ENTRIES, EN);
    expect(groups.map((g) => g.region)).toEqual([
      "sudamerica",
      "europa",
      "asia",
      "africa",
      "internacional",
    ]);
    expect(groups[0]?.countries.map((c) => c.label)).toEqual(["Colombia"]);
    expect(groups[0]?.countries[0]?.entries.map((e) => e.id)).toEqual([1, 3, 2]);
    expect(groups[1]?.countries.map((c) => c.label)).toEqual(["England", "Austria"]);
    expect(groups.at(-1)?.countries.map((c) => c.label)).toEqual([""]);
  });

  test("the search: without accents, by name or by the country as the page writes it", () => {
    const label = (e: { country: string | null }) =>
      e.country === "England" ? "Inglaterra" : (e.country ?? "Internacional");
    expect(searchEntries(ENTRIES, "inglat", label).map((e) => e.id)).toEqual([4, 5]);
    expect(searchEntries(ENTRIES, "PREMIER", label).map((e) => e.id)).toEqual([4]);
    expect(searchEntries(ENTRIES, "japan", label).map((e) => e.id)).toEqual([9]);
    expect(searchEntries(ENTRIES, "  ", label)).toEqual([]);
  });
});

describe("the directory's page", () => {
  test("his own, the ones that play today and the regions, folded; nothing of how much data there is", async () => {
    setLocale("es");
    const out = await html(<DirectoryView entries={ENTRIES} mine={[4]} page />);
    expect(out.indexOf("Las que sigues")).toBeLessThan(out.indexOf("Hoy se juega"));
    expect(out.indexOf("Hoy se juega")).toBeLessThan(out.indexOf("Todas, por región"));
    expect(out).toContain('href="/competitions/4"');
    expect(out).toContain("7 hoy");
    expect(out).toContain("2 partidos");
    expect(out).toContain("Inglaterra");
    expect(out).toContain("Sudamérica");
    expect(out).toContain("1 país · 3 competiciones");
    expect(out).toContain("Torneos internacionales");
    // folded: the rows of a region are drawn when it opens
    expect(out).not.toContain("J1 League");
    for (const gone of ["Nivel", "Destacada", "cobertura", "datos"])
      expect(out).not.toContain(gone);
    // a long name wraps instead of being cut: «AFC Champions League Elite» and «… Two» must not read the same (UX-323)
    expect(out).not.toContain("truncate");
  });

  test("without favourites and without matches today there are only the regions", async () => {
    const rest = ENTRIES.map((e) => ({ ...e, today: 0 }));
    const out = await html(<DirectoryView entries={rest} mine={[]} page />);
    expect(out).not.toContain("Las que sigues");
    expect(out).not.toContain("Hoy se juega");
    expect(out.match(/data-testid="directory-region"/g)).toHaveLength(5);
  });

  test("a full day shows the first ones and how many there are", async () => {
    const many = directoryEntries(
      Array.from({ length: 14 }, (_, i) =>
        cat(100 + i, 5000 + i, `Liga ${i}`, "Spain", "ES", { today: 3 }),
      ),
    );
    const out = await html(<DirectoryView entries={many} mine={[]} page />);
    expect(out.match(/data-testid="directory-row"/g)).toHaveLength(TODAY_SHOWN);
    expect(out).toContain("Ver las 14 que juegan hoy");
  });

  test("a search takes the place of the lists, and says when nothing is called so", async () => {
    const found = await html(
      <DirectoryView entries={ENTRIES} mine={[4]} page initialQuery="colombia" />,
    );
    expect(found.match(/data-testid="directory-row"/g)).toHaveLength(3);
    expect(found).toContain("3 competiciones");
    expect(found).not.toContain("Hoy se juega");
    const none = await html(<DirectoryView entries={ENTRIES} mine={[]} page initialQuery="zzz" />);
    expect(none).toContain("Ninguna competición ni país se llama «zzz».");
  });

  test("with the competition's page closed a row leads to its matches", async () => {
    const out = await html(<DirectoryView entries={ENTRIES} mine={[1]} page={false} />);
    expect(out).toContain('href="/matches?competition=1"');
  });
});
