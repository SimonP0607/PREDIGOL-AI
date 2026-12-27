/// <reference types="bun" />
/** «Las casas que comparamos» (BE-043, UX-143, UX-514): a row per bookmaker with how many matches it has, late ones said in words. */
import { expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { OddsStatus } from "@/lib/api/v1/types_odds_explorer";
import { Bookmakers } from "./OddsStatusPage";

setLocale("es");

const BOOKS: NonNullable<OddsStatus["by_book"]> = [
  { id: 8, name: "Casa Uno", matches: 12, stale: 0, last_read_at: "2026-11-12T12:00:00Z" },
  { id: 11, name: "Casa Dos", matches: 1, stale: 2, last_read_at: "2026-11-12T11:00:00Z" },
];

test("each bookmaker with its matches, the late ones in words, and nothing of how the reading is scheduled", () => {
  const text = renderToStaticMarkup(<Bookmakers books={BOOKS} />).replace(/<[^>]+>/g, " ");
  expect(text.replace(/\s+/g, " ").trim()).toBe(
    "Las casas que comparamos Casa Uno en 12 partidos Casa Dos en 1 partido · 2 con retraso",
  );
});
