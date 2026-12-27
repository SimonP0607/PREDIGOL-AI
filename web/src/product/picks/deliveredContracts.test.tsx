/// <reference types="bun" />
/**
 * Intelligence's delivered contracts (IA-270, IA-271, IA-272, IA-275, IA-276) as the web reads them: only what comes is drawn,
 * nothing is computed here, and every word is in both languages.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { hasKey, setLocale } from "@/lib/i18n";
import type { PickNews } from "@/lib/api/v1/types_product";
import type { Absence } from "@/lib/api/v1/types_center";
import { keyAbsences } from "@/product/match/model";
import { SampleCard } from "@/admin/parlaylab/SampleCard";
import { PickNewsLine } from "./PickNewsLine";
import { t as pt } from "./pickWhyText";
import { t as ot } from "@/product/parlays/builderOptText";

beforeEach(() => setLocale("es"));
afterEach(() => setLocale("es"));

const plain = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const news = (over: Partial<PickNews>): PickNews => ({
  evidence_id: 1,
  relation: "riesgo",
  level: "probable",
  side: "home",
  kind: "injury",
  claim: "Baja probable del portero titular.",
  source: "Marca",
  ...over,
});

describe("the pick's news (IA-276)", () => {
  test("draws nothing without news, and never invents «sin noticias»", () => {
    expect(renderToStaticMarkup(<PickNewsLine news={null} />)).toBe("");
    expect(renderToStaticMarkup(<PickNewsLine news={[]} />)).toBe("");
  });

  test("shows PrediGol's sentence with the level and the source, and counts the rest", () => {
    const html = renderToStaticMarkup(
      <PickNewsLine
        news={[
          news({}),
          news({ evidence_id: 2, relation: "confirma", level: "confirmada", source: null }),
          news({ evidence_id: 3, relation: "contexto" }),
        ]}
      />,
    );
    const text = plain(html);
    expect(html).toContain('data-testid="pick-news"');
    expect((html.match(/data-testid="pick-news-item"/g) ?? []).length).toBe(2);
    expect(text).toContain("Riesgo Baja probable del portero titular.");
    expect(text).toContain("Probable · Marca");
    expect(text).toContain("A favor");
    expect(text).toContain("y 1 noticia más");
  });
});

describe("the weight of an absence (IA-275)", () => {
  const abs = (over: Partial<Absence>): Absence =>
    ({ side: "home", player_id: 1, player: "X", ...over }) as Absence;

  test("the server's judgement rules, first in its order", () => {
    const season = (goals: number) => ({ appearances: 12, lineups: 10, minutes: 900, goals });
    const a = abs({ importance: ["scorer", "starter"], season: season(3) } as Partial<Absence>);
    const b = abs({ player_id: 2, importance: [] });
    // UX-505: the side's best scorer among its absent men, but one goal does not make him «Goleador»: he is what comes next
    const c = abs({
      player_id: 3,
      side: "away",
      importance: ["scorer", "starter"],
      season: season(1),
    } as Partial<Absence>);
    const marks = keyAbsences([a, b, c]);
    expect(marks.get(a)).toBe("scorer");
    expect(marks.has(b)).toBe(false);
    expect(marks.get(c)).toBe("starter");
  });
});

describe("the effective sample judged by the server (IA-272)", () => {
  const effective = {
    settled_combinations: 12,
    settled_clusters: 4,
    days_with_settled: 2,
    status: "muestra_insuficiente" as const,
    minimums: { settled: 100, clusters_observation: 10, clusters: 30, days: 14 },
  };

  test("its status rules over the count of combinations, and the progress is told in groups and days", () => {
    const html = renderToStaticMarkup(
      <SampleCard sample={undefined} min={100} settled={500} effective={effective} />,
    );
    expect(html).toContain('data-testid="lab-sample-insufficient"');
    expect(plain(html)).toContain("Muestra insuficiente");
  });

  test("a sufficient sample says so without the warning", () => {
    const html = renderToStaticMarkup(
      <SampleCard
        sample={undefined}
        min={100}
        settled={0}
        effective={{ ...effective, status: "suficiente" }}
      />,
    );
    expect(html).not.toContain("lab-sample-insufficient");
    expect(html).toContain('data-testid="lab-sample-progress"');
  });
});

describe("the words", () => {
  test("every key these contracts use is in both languages", () => {
    const keys = [
      "pickwhy.anomaly.tag",
      "pickwhy.anomaly.hint",
      "pickwhy.news.title",
      "pickwhy.news.riesgo",
      "pickwhy.news.confirma",
      "pickwhy.news.contexto",
      "pickwhy.level.confirmada",
      "pickwhy.level.probable",
      "pickwhy.level.rumor",
      "pickwhy.level.contradictoria",
    ];
    pt("pickwhy.anomaly.tag");
    ot("builderopt.none");
    for (const k of keys) {
      expect(hasKey(k, "es")).toBe(true);
      expect(hasKey(k, "en")).toBe(true);
    }
    for (const r of [
      "no_candidates",
      "risk_cap",
      "not_reviewed",
      "no_match",
      "too_few_legs",
      "total_odds_cap",
      "no_growth",
    ]) {
      expect(hasKey(`builderopt.reason.${r}`, "es")).toBe(true);
      expect(hasKey(`builderopt.reason.${r}`, "en")).toBe(true);
    }
  });
});

describe("the compact card's reason (IA-277)", () => {
  test("Intelligence's why, in the reader's language, or nothing", async () => {
    const { serverWhy } = await import("@/product/shared/serverWhy");
    const why = {
      verdict: "explicable" as const,
      es: "El rival perdió 5 de 7 fuera.",
      en: "Lost 5 of 7 away.",
      facts: [],
      against: false,
    };
    expect(serverWhy(why)).toBe("El rival perdió 5 de 7 fuera.");
    setLocale("en");
    expect(serverWhy(why)).toBe("Lost 5 of 7 away.");
    expect(serverWhy({ ...why, en: null })).toBe("El rival perdió 5 de 7 fuera.");
    expect(serverWhy(null)).toBeNull();
  });
});

describe("IA-295: the pick of the day's and the parlay leg's short why", () => {
  test("a recorded leg carries Intelligence's sentence in the reader's language; without it, none", async () => {
    const { viewOfRecord } = await import("@/product/parlays/legs");
    const leg = {
      leg_no: 1,
      pick_id: 7,
      match: {
        fixture_id: 3,
        kickoff_at: "2031-06-16T18:00:00Z",
        status_group: "scheduled",
        competition: { id: 1, name: "Liga", country: "CO", logo_url: null, flag_url: null },
        home: { id: 1, name: "A", logo_url: null },
        away: { id: 2, name: "B", logo_url: null },
        score_home: null,
        score_away: null,
      },
      market_key: "1X2",
      selection: "Home",
      line: "0",
      odds: "2.0",
      bookmaker: null,
      p_model: "0.5",
      p_low: "0.45",
      p_market: "0.45",
      ev: "0.1",
      status: "PENDING",
    } as never;
    const withWhy = {
      ...(leg as object),
      why_short: { verdict: "explicable", es: "A gana en casa.", en: "A wins at home." },
    } as never;
    expect(viewOfRecord(withWhy).serverWhy).toBe("A gana en casa.");
    expect(viewOfRecord(leg).serverWhy).toBeNull();
  });
});
