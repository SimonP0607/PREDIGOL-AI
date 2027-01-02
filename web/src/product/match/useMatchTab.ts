/**
 * The open section lives in the URL hash (#stats, #markets...), so it survives a reload or a shared link. A link may also
 * name it in the query, in either language (plan UX, A9; section 25: `?s=noticias`, `?s=estadisticas`, `?s=stats`); the old
 * `#picks` opens the Resumen, where the picks of the match now live.
 *
 * Without either, the section to open depends on the match's state: Resumen before kick-off and once it is over,
 * Estadísticas while it is played.
 *
 * Always six tabs (plan maestro UX/UI 2026, decision 11): Postpartido is no longer one - once the match is over it opens
 * on top of the Resumen, and `#postmatch`, `?s=postpartido` and every old link to it open the Resumen there - and the
 * owner's Avanzado is a button of the page (`#advanced` still opens it, for the owner alone).
 */
import { useCallback, useState } from "react";
import { useNavigate, useRouterState } from "@tanstack/react-router";
import { TAB_KEYS, type TabKey } from "./context";
import type { MatchAvailability } from "@/lib/api/v1/types_availability";
import { present } from "@/lib/api/v1/types_intelligence";
import type { Phase } from "./model";

function isTab(value: string): value is TabKey {
  return (TAB_KEYS as readonly string[]).includes(value);
}

/** What a link may call a section, in Spanish or English (accents optional); `picks` is where they were before A9. */
const ALIASES: Readonly<Record<string, TabKey>> = {
  resumen: "summary",
  summary: "summary",
  picks: "summary",
  analisis: "analysis",
  analysis: "analysis",
  estadisticas: "stats",
  stats: "stats",
  mercados: "markets",
  markets: "markets",
  alineaciones: "lineups",
  lineups: "lineups",
  noticias: "news",
  news: "news",
  postpartido: "postmatch",
  postmatch: "postmatch",
};

export function tabFromLink(value: string | null | undefined): TabKey | null {
  if (!value) return null;
  const key = value.trim().toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  return ALIASES[key] ?? null;
}

/** The section a hash names. The owner's tabs inside Avanzado write theirs behind it («#advanced=&tab=Stats»): it is still Avanzado. */
export function sectionInHash(hash: string): string {
  return hash.split(/[=&]/, 1)[0] ?? "";
}

/**
 * The section a match opens on when the link names none (plan section 25): while it is played, its figures - or its Resumen when it brings
 * none (`bare`): a league nobody measures, or the first minutes, opened on «Esta competición no ofrece…» with what had happened one tab
 * away (UX-646).
 */
export function initialTab(phase: Phase | null, bare = false): TabKey {
  if (phase === "live" && !bare) return "stats";
  return "summary";
}

/** The tab that shows a section: the Postpartido is the third part of the Análisis (UX-275; it was the top of the Resumen). */
export function tabOf(section: TabKey): TabKey {
  return section === "postmatch" ? "analysis" : section;
}

export function useMatchTab(
  fixtureId: string,
  available: readonly TabKey[],
  phase: Phase | null,
  /** The match brings no figures of its own; null while that is not known yet. */
  bare: boolean | null,
): [TabKey, (tab: TabKey) => void] {
  const hash = useRouterState({ select: (s) => sectionInHash(s.location.hash) });
  const searchStr = useRouterState({ select: (s) => s.location.searchStr });
  const navigate = useNavigate();
  const named = isTab(hash)
    ? hash
    : (tabFromLink(hash) ?? tabFromLink(new URLSearchParams(searchStr).get("s")));
  const fromLink = named ? tabOf(named) : null;
  // The state the match had when the page learnt it decides, once: a match that kicks off while its Resumen is open does not
  // move the reader to Estadísticas (the documented way of keeping a value from an earlier render).
  const opening = { id: fixtureId, tab: initialTab(phase, bare === true), sure: bare !== null };
  const [opened, setOpened] = useState<typeof opening | null>(phase === null ? null : opening);
  if (phase !== null && (opened === null || opened.id !== fixtureId)) {
    setOpened(opening);
  } else if (opened?.id === fixtureId && !opened.sure && bare !== null) {
    // its figures were asked for with the match: once their answer is in, the section is settled for good
    setOpened({ ...opened, tab: bare ? "summary" : opened.tab, sure: true });
  }
  const fallback: TabKey = opened?.id === fixtureId ? opened.tab : "summary";
  const requested: TabKey = fromLink ?? fallback;
  const active: TabKey = available.includes(requested)
    ? requested
    : available.includes(fallback)
      ? fallback
      : "summary";

  const select = useCallback(
    (tab: TabKey) => {
      void navigate({
        to: "/matches/$fixtureId",
        params: { fixtureId },
        // The section a reader chose is written down, even the one the match opens on: a match that starts while it is
        // open must not move the reader to another section.
        hash: tab,
        replace: true,
        resetScroll: false,
        hashScrollIntoView: false,
      });
      // Switching from deep in a long tab: bring the new one's top under the sticky bar (the Postpartido is the top of
      // the Resumen, so the same place).
      requestAnimationFrame(() => {
        const anchor = document.getElementById("match-tabs-anchor");
        if (!anchor) return;
        const top = anchor.getBoundingClientRect().top + window.scrollY - 56;
        if (window.scrollY > top + 1) window.scrollTo({ top, behavior: "smooth" });
      });
    },
    [navigate, fixtureId],
  );

  return [active, select];
}

const BASE_TABS: readonly TabKey[] = ["summary", "analysis", "stats", "markets", "lineups", "news"];

/** The tabs of a match: always these six (decision 11), whatever its state and whoever reads it. */
export function tabsFor(noPrices = false): TabKey[] {
  return noPrices ? BASE_TABS.filter((tab) => !PRICE_TABS.includes(tab)) : [...BASE_TABS];
}

/**
 * The tab that IS prices (plan PM, PM-14-07): Mercados. A reader in «solo fútbol» or a pause does not get it. Análisis stays: since
 * UX-275 it is the chronicle and the table, and it leaves out its own markets and picks (UX-456).
 */
export const PRICE_TABS: readonly TabKey[] = ["markets"];

/** What the page may show: the tabs (the six, or the ones the coverage leaves) and, for the owner, the research view behind its button. */
export function sectionsFor(admin: boolean, tabs: readonly TabKey[] = BASE_TABS): TabKey[] {
  return admin ? [...tabs, "advanced"] : [...tabs];
}

/** PrediGol computed no probability for the match result, in a competition C-16 grades C or D for it. */
export function withoutForecast(availability: Pick<MatchAvailability, "markets"> | null): boolean {
  const result = availability?.markets.find((m) => m.key === "1X2" || m.matrix_market === "1X2");
  const level = result ? present(result.level) : null;
  return result !== undefined && !result.prob_computed && (level === "C" || level === "D");
}

/**
 * The tabs of a match read from C-16 (plan PM, PM-14-02, láminas I01 and I04; UX-177), only with `FBI_MATCH_COVERAGE` on: the same
 * six in the same order, less the ones that would open on nothing in this competition - never one that has something to show.
 *  - Alineaciones: kept whenever C-16, or the match's own sheet, says the match has its line-up; gone when a played match has none, and before kick-off when
 *    C-16 grades the line-ups D (the competition does not deliver them; C still shows the line-up alone).
 *  - Mercados: gone when no market exists for the match in C-16 and the page holds no price for it either.
 *  - Análisis: gone when PrediGol computed no probability for the match result and C-16 grades that market C or D (lámina I04:
 *    «sin probabilidad de PrediGol» in C and D), unless the match has its chronicle, which is read whole there (UX-459); a market
 *    C-16 does not list leaves it.
 * Resumen, Estadísticas and Noticias always stay: the result, the events and the table are in every level.
 * Without C-16 (off, or not answered) the six, as always.
 */
export function tabsForCoverage(
  availability: Pick<MatchAvailability, "blocks" | "markets"> | null,
  opts: {
    pricesShown: boolean;
    noPrices?: boolean;
    /** The match was played (finished, awaiting its result or abandoned): its line-up is known to exist or not. */
    played?: boolean;
    /** The match has its chronicle written. */
    chronicle?: boolean;
    /** The match's own sheet has both line-ups, whatever C-16 knows of it yet (UX-646). */
    lineups?: boolean;
  },
): TabKey[] {
  const noPrices = opts.noPrices === true;
  if (!availability) return tabsFor(noPrices);
  const lineups = availability.blocks.find((b) => b.key === "lineups");
  const lineupsLevel = lineups && lineups.reason !== "sin_medir" ? present(lineups.level) : null;
  const anyMarket = availability.markets.some((m) => m.exists);
  const noReading = withoutForecast(availability) && opts.chronicle !== true;
  return BASE_TABS.filter((tab) => {
    if (noPrices && PRICE_TABS.includes(tab)) return false;
    if (tab === "lineups") {
      // PM-14-02 (PM's test of 13-dic-2026 over 208 played matches): a match whose line-up C-16 says it has keeps the tab whatever
      // its competition grades - two Coupe de France ties and a Taça de Portugal one have it at D -; a played match without one loses
      // it; before kick-off (and in play) the competition's level decides, as before.
      if (lineups?.exists || opts.lineups) return true;
      if (opts.played) return false;
      return lineupsLevel !== "D";
    }
    if (tab === "markets") return anyMarket || opts.pricesShown;
    if (tab === "analysis") return !noReading;
    return true;
  });
}
