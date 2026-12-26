/// <reference types="bun" />
/** The Parlays page beside its selections (sheets L01/L02): «Copiar», how far one over several days is and what is different in one. */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { MatchRef, ParlayRecord, ParlayRecordLeg } from "@/lib/api/v1/types_records";
import { ParlayRecordCard } from "@/product/records/ParlayRecordCard";
import { parlayCopyText } from "./copyText";
import { MultiDayNotes } from "./MultiDayNotes";
import { CopyParlayButton } from "./CopyParlayButton";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const text = (m: string) =>
  m
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

const DAY = 24 * 60 * 60_000;
const at = (days: number) => new Date(Date.UTC(2026, 9, 12, 18) + days * DAY).toISOString();

function match(id: number, days: number, home: string, away: string): MatchRef {
  return {
    fixture_id: id,
    kickoff_at: at(days),
    status_group: "scheduled",
    status_short: "NS",
    phase: "scheduled",
    competition: { id: 1, name: "Liga", country: "Chile", logo_url: null, flag_url: null },
    home: { id: id * 10, name: home, logo_url: null },
    away: { id: id * 10 + 1, name: away, logo_url: null },
    score_home: null,
    score_away: null,
  };
}

function leg(n: number, status: ParlayRecordLeg["status"], m: MatchRef): ParlayRecordLeg {
  return {
    leg_no: n,
    pick_id: 9000 + n,
    match: m,
    market_key: "OU",
    selection: "Over",
    line: "2.5",
    odds: "1.92",
    bookmaker: "Casa Uno",
    p_model: "0.58",
    p_low: "0.52",
    p_market: "0.5",
    ev: "0.1",
    status,
    why: null,
  };
}

function parlay(kind: ParlayRecord["kind"], legs: ParlayRecordLeg[]): ParlayRecord {
  return {
    id: 1,
    kind,
    day: "2026-10-12",
    source: "qualified",
    rule_version: "parlay-v1",
    status: "ACTIVE",
    min_legs: 2,
    max_legs: 5,
    window_from: at(-1),
    window_to: at(3),
    combined_odds: "5.92",
    p_all_low: "0.18",
    expected_log_growth: null,
    ready_at: null,
    settled_at: null,
    profit_units: null,
    legs,
  };
}

const THREE = () =>
  parlay("multiday", [
    leg(1, "WIN", match(1, -1, "Bahía Azul", "Ciudad Jardín")),
    leg(2, "PENDING", match(2, 0, "Cordillera", "Altiplano")),
    leg(3, "PENDING", match(3, 2, "Los Nevados", "Unión Caribe")),
  ]);

/** The line under the header that says how far a parlay is; none: "". */
const progress = (out: string) =>
  text(out.match(/data-testid="parlay-progress"[\s\S]*?<\/p>/)?.[0].replace(/^[^>]*>/, "") ?? "");

describe("a parlay says how far it is (L02)", () => {
  test("one over several days: how many are right, a bar per selection and the day it ends", async () => {
    const out = await html(<ParlayRecordCard kind="multiday" parlay={THREE()} />);
    expect(progress(out)).toMatch(/^1 de 3 acertadas · termina el .*14 oct/);
    expect(out.match(/h-1\.5 max-w-7/g)).toHaveLength(3);
  });

  test("once every selection is decided it no longer says when it ends", async () => {
    const done = THREE();
    done.legs = done.legs.map((l) => ({ ...l, status: "WIN" as const }));
    const out = await html(<ParlayRecordCard kind="multiday" parlay={done} />);
    expect(progress(out)).toBe("3 de 3 acertadas");
  });

  test("the day's says it only once it has begun", async () => {
    const legs = THREE().legs;
    const still = await html(
      <ParlayRecordCard kind="daily" parlay={parlay("daily", legs.slice(1))} />,
    );
    expect(progress(still)).toBe("");
    const begun = await html(
      <ParlayRecordCard kind="daily" parlay={parlay("daily", legs.slice(0, 2))} />,
    );
    expect(progress(begun)).toBe("1 de 2 acertadas");
  });
});

describe("«Copiar» (L01)", () => {
  test("the text has the title, each selection with its match and odds, and the total odds", () => {
    const out = parlayCopyText(parlay("daily", THREE().legs.slice(1)), "daily");
    const lines = out.split("\n");
    expect(lines[0]).toBe("Parlay del día");
    expect(lines).toHaveLength(4);
    expect(lines[1]).toContain("Cordillera – Altiplano");
    expect(lines[1]).toContain("1,92");
    expect(lines[3]).toBe("Cuota total 5,92");
  });

  test("there is no button without a parlay", async () => {
    expect(await html(<CopyParlayButton parlay={null} kind="daily" />)).toBe("");
    const withLegs = await html(<CopyParlayButton parlay={THREE()} kind="multiday" />);
    expect(withLegs).toContain('data-testid="parlay-copy"');
    expect(text(withLegs)).toContain("Copiar");
  });
});

describe("what is different in one over several days (L02)", () => {
  test("two facts, with nothing about a result", async () => {
    const out = text(await html(<MultiDayNotes />));
    expect(out).toBe(
      "En uno de varios días Tarda más. Hasta el último partido no sabes si ganaste. " +
        "Se sabe menos. De los últimos partidos puede no haber todavía alineaciones ni noticias.",
    );
  });
});
