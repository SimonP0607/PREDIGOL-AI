/// <reference types="bun" />
/**
 * UX-533: before a match, the corners and the shots say that PrediGol's figures already count with who plays, and with what (C-14 1.6,
 * `who_plays`). Not the cards, which do not get better with it; not once it has started; and nothing while the figures do not know it.
 */
import { afterAll, beforeAll, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { live } from "@/lib/api/v1/queries";
import type { WhoPlays } from "@/lib/api/v1/types_stats";
import { getLocale, setLocale } from "@/lib/i18n";
import type { MatchCtx } from "./context";
import { WhoPlaysLine } from "./MarketsTab";

const before = getLocale();
beforeAll(() => setLocale("es"));
afterAll(() => setLocale(before));

function said(
  category: "corners" | "shots" | "cards",
  basis: WhoPlays["basis"] | null,
  phase: MatchCtx["phase"] = "scheduled",
): string {
  const client = new QueryClient({ defaultOptions: { queries: { enabled: false } } });
  const who_plays = basis ? { basis, as_of: "2026-12-27T13:00:00Z" } : undefined;
  client.setQueryData(live.matchMarketProbs("7", false).queryKey, { data: { who_plays } });
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <AuthContextForTests.Provider value={{ user: { market_probs: true } } as never}>
        <WhoPlaysLine ctx={{ fixtureId: "7", phase } as MatchCtx} category={category} />
      </AuthContextForTests.Provider>
    </QueryClientProvider>,
  );
}

test("the corners and the shots say with what they count", () => {
  const lineups = "Estos pronósticos ya cuentan con las alineaciones oficiales.";
  expect(said("corners", "alineaciones_oficiales")).toContain(lineups);
  expect(said("shots", "alineaciones_oficiales")).toContain(lineups);
  expect(said("shots", "bajas_conocidas")).toContain("ya cuentan con las bajas que se conocen.");
});

test("nothing for the cards, once it has started, or while the figures do not know it", () => {
  expect(said("cards", "alineaciones_oficiales")).toBe("");
  expect(said("corners", "alineaciones_oficiales", "live")).toBe("");
  expect(said("corners", null)).toBe("");
});
