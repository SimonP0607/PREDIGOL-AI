/// <reference types="bun" />
/**
 * The blocks of the Parlays page (UX-513): PrediGol's own - one card, or a line that says why there is none -, and one's own: where to begin,
 * what is already in Mi parlay and the ones still to play.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { live } from "@/lib/api/v1/queries";
import type { BuiltParlay } from "@/lib/api/v1/types_builder";
import type { PickWhy } from "@/lib/api/v1/types_product";
import type {
  DailyBoard,
  MatchRef,
  ParlayRecord,
  ParlayRecordLeg,
  UserParlay,
} from "@/lib/api/v1/types_records";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { SlipLeg } from "@/product/records/model";
import { SlipContext } from "@/product/records/slipContext";
import { availableText, BuilderSheet } from "./BuilderSheet";
import { ParlayBuilder, windowText } from "./Builder";
import { BUILDER_HOURS, DEFAULT_BUILDER, toBuilderQuery } from "./builderForm";
import { chosenLines } from "./chosen";
import { builtKinds, OursView } from "./OursBlock";
import { MineView, OwnCard } from "./OwnBlock";
import { adviceText, noneText } from "./noneText";
import { OneIn } from "./OneIn";
import { EntriesView } from "./ParlaysHistoryPage";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

async function html(
  node: ReactNode,
  legs: SlipLeg[] = [],
  qc = new QueryClient(),
): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <QueryClientProvider client={qc}>
          <SlipContext.Provider
            value={{
              legs,
              has: () => false,
              toggle: () => undefined,
              remove: () => undefined,
              clear: () => undefined,
              load: () => undefined,
              undo: null,
              restore: () => undefined,
              open: false,
              setOpen: () => undefined,
              panel: null,
              registerPanel: () => () => undefined,
            }}
          >
            {node}
          </SlipContext.Provider>
        </QueryClientProvider>
      ),
    }),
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

const HOUR = 60 * 60_000;

function match(id: number, hours: number): MatchRef {
  return {
    fixture_id: id,
    kickoff_at: new Date(Date.now() + hours * HOUR).toISOString(),
    status_group: "scheduled",
    status_short: "NS",
    phase: "scheduled",
    competition: { id: 1, name: "Liga", country: "Chile", logo_url: null, flag_url: null },
    home: { id: id * 10, name: `Local ${id}`, logo_url: null },
    away: { id: id * 10 + 1, name: `Visita ${id}`, logo_url: null },
    score_home: null,
    score_away: null,
  };
}

const leg = (n: number, status: ParlayRecordLeg["status"] = "PENDING"): ParlayRecordLeg => ({
  leg_no: n,
  pick_id: 9000 + n,
  match: match(n, n),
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
});

const parlay = (kind: ParlayRecord["kind"], over: Partial<ParlayRecord> = {}): ParlayRecord => ({
  id: kind === "daily" ? 1 : 2,
  kind,
  day: "2026-10-12",
  source: "qualified",
  rule_version: "parlay-v1",
  status: "READY",
  min_legs: 2,
  max_legs: 5,
  window_from: "2026-10-12T05:00:00Z",
  window_to: "2026-10-13T05:00:00Z",
  combined_odds: "3.69",
  p_all_low: "0.27",
  expected_log_growth: null,
  ready_at: null,
  settled_at: null,
  profit_units: null,
  legs: [leg(1), leg(2)],
  ...over,
});

const board = (over: Partial<DailyBoard> = {}): DailyBoard =>
  ({
    day: "2026-10-12",
    evaluation_mode: false,
    set: null,
    daily_parlay: null,
    multiday_parlay: null,
    reason: null,
    previous_day_open: false,
    ...over,
  }) as unknown as DailyBoard;

describe("«Los de PrediGol»", () => {
  test("both: a switch, and one card at a time", async () => {
    const both = board({ daily_parlay: parlay("daily"), multiday_parlay: parlay("multiday") });
    expect(builtKinds(both)).toEqual(["daily", "multiday"]);
    const out = await html(<OursView board={both} />);
    expect(out).toContain('data-testid="parlay-kind"');
    expect(out).toContain('data-testid="parlay-record-daily"');
    expect(out).not.toContain('data-testid="parlay-record-multiday"');
  });

  test("one alone: its card, no switch, and a line for the other", async () => {
    const out = await html(<OursView board={board({ multiday_parlay: parlay("multiday") })} />);
    expect(out).not.toContain('data-testid="parlay-kind"');
    expect(out).toContain('data-testid="parlay-record-multiday"');
    expect(text(out)).toContain("Del día, por ahora no hay.");
  });

  test("none: why, in a line, and never an empty card for each", async () => {
    const out = await html(<OursView board={board()} />);
    expect(text(out)).toBe(
      "Hoy PrediGol no tiene parlay Se arma con los picks del día, y hoy no hay ninguno. Ver por qué",
    );
    expect(out).toContain('href="/picks"');
    // picks there are, but none that go together: no door to a reason that is another
    const some = await html(
      <OursView board={board({ set: { items: [{}] } as unknown as DailyBoard["set"] })} />,
    );
    expect(text(some)).toBe(
      "Hoy PrediGol no tiene parlay Se arma con dos picks o más que se puedan combinar, y hoy no los hay.",
    );
    const building = await html(
      <OursView
        board={board({ daily_parlay: parlay("daily", { status: "BUILDING", legs: [] }) })}
      />,
    );
    expect(text(building)).toContain("Lo estamos armando");
  });
});

describe("the ones born from the readings of their matches (IA-726)", () => {
  const born = (over: Partial<ParlayRecord> = {}) =>
    parlay("daily", {
      source: "evaluation",
      rule_version: "reading-parlays-v1",
      legs: [
        {
          ...leg(1),
          pick_id: null,
          p_low: null,
          why_short: {
            verdict: "explicable",
            es: "Kairat lleva 8 partidos sin perder.",
            en: "Kairat are 8 matches unbeaten.",
            facts: ["P:form.home"],
            against: false,
          } as PickWhy,
        },
        { ...leg(2), pick_id: null, p_low: null },
      ],
      reading: {
        size: "cinco",
        bookmaker: "Casa Uno",
        one_in: 4,
        p_market: "0.2",
        hardest_leg: 1,
        falls_by_one: "0.62",
        multiplied: null,
        units: "0.5",
        elsewhere: [{ bookmaker: "Casa Dos", odds: "3.51" }],
      },
      ...over,
    });

  test("its card says why each one is there, with no cautious end it does not have, and the bookmakers' own figure", async () => {
    const mine = born();
    const out = text(
      await html(
        <OursView board={board({ evaluation_mode: true, daily_parlay: mine, parlays: [mine] })} />,
      ),
    );
    expect(out).toContain("Kairat lleva 8 partidos sin perder.");
    expect(out).toContain("PrediGol le da un 58 %; las casas, un 50 %.");
    expect(out).not.toContain("Siendo prudentes con nuestro pronóstico, al menos");
    expect(out).toContain("Según las casas, pasa 1 de cada 5 veces.");
  });

  test("it says in which house, which one fails first, its unit, and when a reading no longer holds one (IA-729)", async () => {
    const mine = born();
    mine.legs[0]!.reading_now = "holds";
    mine.legs[1]!.reading_now = "gone";
    const drawn = (p: ParlayRecord) => html(<OursView board={board({ daily_parlay: p })} />);
    const out = await drawn(mine);
    expect(text(out)).toContain(
      "Todas son cuotas de Casa Uno: un parlay se arma en una sola casa. La más difícil es la número 1. De los parlays así que se pierden, el 62 % cae por una sola selección. Con la regla de las unidades llevaría 0,5. Solo lo ves tú.",
    );
    expect(out.match(/data-testid="leg-reading-now"/g)).toHaveLength(1);
    expect(text(out)).toContain("La lectura del partido ya no la sostiene");
    mine.legs[1]!.reading_now = "waits";
    expect(text(await drawn(mine))).toContain("Depende de un jugador en duda");
    // once it ended, which one was the hardest says nothing; in which house it was made does
    const lost = text(await drawn(born({ status: "LOST", profit_units: "-1" })));
    expect(lost).toContain("Todas son cuotas de Casa Uno");
    expect(lost).not.toContain("La más difícil");
    // one of the method of before has nothing of this to say
    expect(await drawn(parlay("daily"))).not.toContain("parlay-reading-notes");
  });

  test("of two things of one match it says what they pay together, and that it is not what multiplying them says", async () => {
    const both = born({ combined_odds: "3.10" });
    both.reading = {
      ...both.reading!,
      size: "dos_cosas",
      hardest_leg: null,
      falls_by_one: null,
      units: "0.25",
    };
    const out = text(await html(<OursView board={board({ daily_parlay: both })} />));
    expect(out).toContain("2 selecciones de un mismo partido");
    expect(out).toContain(
      "Las selecciones 1 y 2 son del mismo partido, y lo que pase en una pesa en la otra: juntas pagan 3,10 en Casa Uno, no los 3,69 de multiplicarlas. Con la regla de las unidades llevaría 0,25.",
    );
    expect(out).not.toContain("un parlay se arma en una sola casa");
  });

  test("every one of the day is there, one for each total, and the ones of several days go under their own name", async () => {
    const two = born({ id: 1, combined_odds: "2.01" });
    const five = born({ id: 2, combined_odds: "4.58" });
    const far = { ...parlay("multiday", { id: 3, combined_odds: "18.96" }) };
    const all = board({
      evaluation_mode: true,
      daily_parlay: five,
      multiday_parlay: far,
      parlays: [two, five, far],
    });
    expect(builtKinds(all)).toEqual(["daily", "multiday"]);
    const out = text(await html(<OursView board={all} />));
    expect(out).toContain("2,01");
    expect(out).toContain("4,58");
    expect(out).not.toContain("18,96");
    // the board of before, without the list, goes on showing its one
    const before = text(await html(<OursView board={board({ daily_parlay: five })} />));
    expect(before.split("4,58").length).toBe(2);
  });

  test("a day without one says where they come from, and sends nobody to the picks", async () => {
    const out = await html(<OursView board={board({ evaluation_mode: true, parlays: [] })} />);
    expect(text(out)).toBe(
      "Hoy PrediGol no tiene parlay Salen cada mañana de lo que dice la lectura de los partidos. Hoy no hubo con qué, o todavía no es la hora.",
    );
    expect(out).not.toContain('href="/picks"');
  });

  test("the builder says how it chose, in which house and by how much one like it fails", () => {
    const made = {
      legs: [{}, {}, {}],
      reading: {
        bookmaker_id: 8,
        bookmaker: "Casa Uno",
        one_in: 5,
        hardest: 1,
        falls_by_one: "0.62",
        with_reasons: 2,
      },
    } as unknown as BuiltParlay;
    expect(chosenLines(made).map((x) => x.replace(/[\u00a0\u202f]/g, " "))).toEqual([
      "2 de las 3 salen de la lectura de su partido y dicen por qué.",
      "De todas las combinaciones que llegan a esa cuota, es la que menos le deja a la casa.",
      "Todas son cuotas de Casa Uno: un parlay se arma en una sola casa.",
      "Ninguna va en contra de lo que dice la lectura de su partido.",
      "La más difícil es la número 2. De los parlays así que se pierden, el 62 % cae por una sola selección.",
    ]);
  });
});

describe("«Que lo arme PrediGol» from the readings of the matches (IA-730)", () => {
  const body = (over: Partial<BuiltParlay> = {}) =>
    ({
      status: "ok",
      reason: null,
      rule_version: "reading-parlays-v1",
      filters: { hours: 24, min_legs: 2, max_legs: 8, total_odds: "5" },
      funnel: { combinable: 40, matches: 15 },
      competitions: [],
      legs: [],
      houses: [
        { id: 8, name: "Casa Uno", matches: 15 },
        { id: 9, name: "Casa Dos", matches: 12 },
      ],
      ...over,
    }) as unknown as BuiltParlay;
  const signedIn = (node: ReactNode) => (
    <AuthContextForTests.Provider value={{ shadowPreview: false } as never}>
      {node}
    </AuthContextForTests.Provider>
  );
  const answers = (hours: number, answer: BuiltParlay) => {
    const qc = new QueryClient();
    const { queryKey } = live.builtParlay(toBuilderQuery({ ...DEFAULT_BUILDER, hours }), undefined);
    qc.setQueryData(queryKey, { status: "ok", data: answer, reason: null, meta: {} });
    return qc;
  };

  test("first, which odds to reach and with what; then when, how many, and in which house", async () => {
    const out = await html(signedIn(<ParlayBuilder />), [], answers(24, body()));
    const said = text(out);
    expect(said).toContain("Dices a qué cuota quieres llegar");
    expect(said).toContain("A qué cuota quieres llegar 2 5 20 200 Otra");
    expect(out).toMatch(/aria-pressed="true"[^>]*>5</);
    expect(said).toContain("Con qué selecciones Solo con razones Todo el mercado");
    expect(said).toContain("La que menos se queda Casa Uno Casa Dos");
    // a match is read two days ahead, and the limit of the total is what is asked for
    expect(said).not.toContain("3 días");
    expect(out).not.toContain("builder-max-total");
    const before = await html(
      signedIn(<ParlayBuilder />),
      [],
      answers(24, body({ rule_version: "builder-v2" })),
    );
    expect(before).not.toContain("builder-total");
    expect(before).not.toContain("builder-house");
    expect(before).toContain("builder-max-total");
    expect(text(before)).toContain("3 días");
  });

  test("without a parlay it says what does not reach, and what to change", () => {
    const none = (reason: BuiltParlay["reason"], filters: object = {}) =>
      body({
        status: "no_valid_parlay",
        reason,
        filters: {
          hours: 24,
          min_legs: 2,
          max_legs: 4,
          total_odds: "200",
          ...filters,
        } as BuiltParlay["filters"],
      });
    expect(noneText(none("total_odds_cap"))).toBe(
      "Con lo que hay ahora, de 2 a 4 selecciones de una misma casa no llegan a cuota 200.",
    );
    expect(adviceText(none("total_odds_cap"))).toBe(
      "Prueba con más horas, con más selecciones o con todo el mercado.",
    );
    expect(noneText(none("total_odds_cap", { total_odds: undefined }))).toBe(
      "Con lo que hay ahora no salen de 2 a 4 selecciones de una misma casa.",
    );
    expect(noneText(none("no_candidates"))).toBe(
      "Todavía no hay partidos leídos que empiecen en las próximas 24 horas.",
    );
    expect(noneText(none("no_match"))).toBe("Hay selecciones, pero ninguna cumple tus filtros.");
  });

  test("the door says where it chooses from; with nothing read yet there is no door", async () => {
    const widest = Math.max(...BUILDER_HOURS);
    const open = await html(signedIn(<BuilderSheet />), [], answers(widest, body()));
    expect(text(open)).toContain("Ahora hay 40 selecciones para combinar, en 15 partidos.");
    expect(text(open)).toContain("la combinación que menos le deja a la casa");
    const shut = await html(
      signedIn(<BuilderSheet />),
      [],
      answers(widest, body({ status: "no_valid_parlay", reason: "no_candidates" })),
    );
    expect(shut).toContain('data-testid="parlay-builder-none"');
    expect(text(shut)).toContain("los partidos se leen dos días antes");
  });
});

describe("how often all of them are right, by the bookmakers", () => {
  const why = (over: object) => {
    const qc = new QueryClient();
    const data = {
      version: "parlay-why-v2",
      kind: "daily",
      status: "ok",
      legs: [],
      one_in: 5,
      ...over,
    };
    qc.setQueryData(["v1", "parlay-why", "daily"], { status: "ok", data, reason: null, meta: {} });
    return qc;
  };
  test("one line, and none without a figure or a parlay", async () => {
    expect(text(await html(<OneIn kind="daily" />, [], why({})))).toBe(
      "Según las casas, pasa 1 de cada 5 veces.",
    );
    expect(await html(<OneIn kind="daily" />, [], why({ one_in: null }))).toBe("");
    expect(await html(<OneIn kind="daily" />, [], why({ status: "no_valid_parlay" }))).toBe("");
    expect(await html(<OneIn kind="daily" />)).toBe("");
  });
});

describe("«Arma el tuyo»", () => {
  test("with nothing in Mi parlay it says how, and leads to the odds and the matches", async () => {
    const out = await html(<OwnCard />);
    expect(text(out)).toContain("Toca las cuotas que te gusten");
    expect(out).toContain('href="/odds"');
    expect(out).toContain('href="/matches"');
    // what a parlay risks is in view, never folded
    expect(out).toContain('data-testid="parlays-risk"');
    // a button that opened an empty sheet is not offered
    expect(out).not.toContain('data-testid="parlays-build-own"');
  });

  test("with selections in Mi parlay it says how many and what they pay together, and opens it", async () => {
    const pick = (id: number, odds: string) =>
      ({
        key: String(id),
        fixture_id: id,
        market_key: "1X2",
        selection: "Home",
        line: "0",
        odds,
        home: "Nacional",
        away: "Millonarios",
        kickoff_at: "2032-10-15T20:00:00Z",
      }) as SlipLeg;
    const one = text(await html(<OwnCard />, [pick(1, "2.00")]));
    expect(one).toContain("Ya tienes 1 selección en Mi parlay. Con una más, ya es un parlay.");
    const out = await html(<OwnCard />, [pick(1, "2.00"), pick(2, "1.85")]);
    expect(text(out)).toContain("Ya tienes 2 selecciones en Mi parlay.");
    expect(text(out)).toContain("3,70 Cuota total");
    expect(text(out)).not.toContain("Con una más");
    expect(out).toContain('data-testid="parlays-build-own"');
  });

  test("the reader's still to play: the soonest first, three at most, each a way to Mis picks; none, nothing", async () => {
    const mine = (id: number, hours: number) =>
      ({
        id,
        name: `Mío ${id}`,
        status: "READY",
        combined_odds: "4.10",
        legs: [
          { leg_no: 1, status: "PENDING", match: match(id, hours) },
          { leg_no: 2, status: "PENDING", match: match(id + 50, hours + 2) },
        ],
      }) as unknown as UserParlay;
    expect(await html(<MineView parlays={[]} />)).toBe("");
    const out = await html(
      <MineView parlays={[mine(1, 40), mine(2, 3), mine(3, 20), mine(4, 90)]} />,
    );
    expect(out.match(/data-testid="parlays-mine-row"/g)).toHaveLength(3);
    const said = text(out);
    expect(said.indexOf("Mío 2")).toBeLessThan(said.indexOf("Mío 3"));
    expect(said.indexOf("Mío 3")).toBeLessThan(said.indexOf("Mío 1"));
    expect(said).not.toContain("Mío 4");
    expect(said).toContain("4,10");
  });
});

describe("«Que lo arme PrediGol»", () => {
  test("how many selections there are now, and a window in hours or in days", () => {
    expect(availableText({ combinable: 12, matches: 9 })).toBe(
      "Ahora hay 12 selecciones para combinar, en 9 partidos.",
    );
    expect(windowText(6)).toBe("6 h");
    expect(windowText(24)).toBe("24 h");
    expect(windowText(72)).toBe("3 días");
  });
});

describe("PrediGol's earlier parlays (L05)", () => {
  test("by day, a line each, with how it ended; its selections one tap away", async () => {
    const won = parlay("daily", {
      status: "WON",
      profit_units: "2.69",
      legs: [leg(1, "WIN"), leg(2, "WIN")],
    });
    const out = await html(
      <EntriesView
        entries={[
          { day: "2026-10-12", kind: "daily", parlay: won, evaluation: false },
          { day: "2026-10-11", kind: "multiday", parlay: parlay("multiday"), evaluation: false },
        ]}
      />,
    );
    const said = text(out);
    expect(said).toContain("1 de 1 ganado · 1 por terminar");
    expect(out.match(/data-testid="parlays-history-day"/g)).toHaveLength(2);
    expect(said).toContain("Ganado · Acertó 2 de 2");
    expect(said).toMatch(/\+2,69/);
    expect(out.match(/<details/g)).toHaveLength(2);
  });

  test("none in those days: it says when PrediGol builds one", async () => {
    const said = text(await html(<EntriesView entries={[]} />));
    expect(said).toContain("PrediGol no armó parlays en estos días");
    expect(said).toContain("Solo arma uno cuando hay picks que se puedan combinar.");
  });
});
