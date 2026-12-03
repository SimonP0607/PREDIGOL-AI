/// <reference types="bun" />
/** What UX-279 adds to the Parlays page (sheets L01/L02): «Copiar», the progress of a multi-day parlay and what to look at in one. */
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
import { MultiDayProgress } from "./MultiDayProgress";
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

describe("the multi-day parlay says how far it is (L02)", () => {
  test("«Va 1 de 3», a segment per selection and the day it closes", async () => {
    const out = await html(<MultiDayProgress parlay={THREE()} />);
    expect(text(out)).toContain("Va 1 de 3");
    expect(text(out)).toContain("cierra el");
    expect(out.match(/<i class="h-2 flex-1/g)).toHaveLength(3);
    expect(out.match(/bg-primary/g)).toHaveLength(1);
  });

  test("once every selection is decided it no longer says when it closes", async () => {
    const done = THREE();
    done.legs = done.legs.map((l) => ({ ...l, status: "WIN" as const }));
    const out = await html(<MultiDayProgress parlay={done} />);
    expect(text(out)).toContain("Va 3 de 3");
    expect(text(out)).not.toContain("cierra el");
  });

  test("the multi-day card shows it, the day's card does not", async () => {
    const multi = await html(<ParlayRecordCard kind="multiday" parlay={THREE()} />);
    expect(multi).toContain('data-testid="parlay-progress"');
    const day = await html(
      <ParlayRecordCard kind="daily" parlay={parlay("daily", THREE().legs.slice(1))} />,
    );
    expect(day).not.toContain('data-testid="parlay-progress"');
  });
});

describe("«Copiar» (L01)", () => {
  test("the text has the title, each selection with its match and price, and the combined price", () => {
    const out = parlayCopyText(parlay("daily", THREE().legs.slice(1)), "daily");
    const lines = out.split("\n");
    expect(lines[0]).toBe("Parlay del día");
    expect(lines).toHaveLength(4);
    expect(lines[1]).toContain("Cordillera – Altiplano");
    expect(lines[1]).toContain("1,92");
    expect(lines[3]).toBe("Cuota combinada 5,92");
  });

  test("there is no button without a parlay", async () => {
    expect(await html(<CopyParlayButton parlay={null} kind="daily" />)).toBe("");
    const withLegs = await html(<CopyParlayButton parlay={THREE()} kind="multiday" />);
    expect(withLegs).toContain('data-testid="parlay-copy"');
    expect(text(withLegs)).toContain("Copiar");
  });
});

describe("what to look at in a multi-day parlay (L02)", () => {
  test("three facts, the last one a warning, with nothing about a result", async () => {
    const out = text(await html(<MultiDayNotes />));
    expect(out).toContain("Qué mirar en un multi-día");
    expect(out).toContain("Tarda más en cerrarse.");
    expect(out).toContain("Hay menos información.");
    expect(out).toContain("Si una falla, se pierde todo,");
  });
});
