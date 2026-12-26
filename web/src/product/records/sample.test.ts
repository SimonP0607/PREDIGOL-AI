/// <reference types="bun" />
import { afterAll, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { setLocale } from "@/lib/i18n";
import type { PicksTally } from "@/lib/api/v1/types_mypicks";
import { CONCLUSIVE, MIN_SAMPLE, sampleLine } from "./sample";
import { bandLabel, countsText, lineValueText, signedPct } from "./picksText";

afterAll(() => setLocale("es"));

/** Intl puts a no-break space before «%» in Spanish: compared as a plain one. */
const plain = (s: string | null) => (s ?? "").replace(/[\u00a0\u202f]/g, " ");

describe("the sample of a result in Mis picks (plan UX, B5, section 30)", () => {
  test("the numbers are the server's and «Cómo le va a PrediGol»'s: 25 to show, 100 to conclude", () => {
    expect(MIN_SAMPLE).toBe(25);
    expect(CONCLUSIVE).toBe(100);
  });

  test("below 25 settled only the counts and from how many the figures appear", () => {
    setLocale("es");
    expect(sampleLine({ n: 1, margin: null })).toBe(
      "Con 1 terminado es pronto: las unidades, el acierto y la rentabilidad salen desde 25.",
    );
    expect(sampleLine({ n: 24, margin: 0.2 })).toBe(
      "Con 24 terminados es pronto: las unidades, el acierto y la rentabilidad salen desde 25.",
    );
    setLocale("en");
    expect(sampleLine({ n: 12, margin: null })).toBe(
      "With 12 finished it is early: the units, the hit rate and the return show from 25.",
    );
  });

  test("from 25 how far luck moves the return - the plan's margins: ±20 points with 25, ±14 with 50, ±10 with 100, ±5 with 400 -, and below 100 that nothing can be concluded yet", () => {
    setLocale("es");
    expect(sampleLine({ n: 50, margin: 0.1414 })).toBe(
      "Con 50 terminados todavía no se puede concluir: solo por suerte, la rentabilidad se mueve ±14 puntos.",
    );
    expect(sampleLine({ n: 400, margin: 0.05 })).toBe(
      "Con 400 terminados, la rentabilidad se mueve ±5 puntos solo por suerte.",
    );
    setLocale("en");
    expect(sampleLine({ n: 25, margin: 0.2 })).toBe(
      "With 25 finished nothing can be concluded yet: by luck alone the return moves ±20 points.",
    );
    expect(sampleLine({ n: 100, margin: 0.1 })).toBe(
      "With 100 finished, the return moves ±10 points by luck alone.",
    );
  });

  test("the server's own numbers are followed when it sends them", () => {
    setLocale("es");
    expect(sampleLine({ n: 30, margin: 0.18, min: 40, conclusive: 200 })).toBe(
      "Con 30 terminados es pronto: las unidades, el acierto y la rentabilidad salen desde 40.",
    );
    expect(sampleLine({ n: 150, margin: 0.08, min: 40, conclusive: 200 })).toBe(
      "Con 150 terminados todavía no se puede concluir: solo por suerte, la rentabilidad se mueve ±8 puntos.",
    );
  });
});

const tally = (patch: Partial<PicksTally>): PicksTally => ({
  total: 0,
  pending: 0,
  won: 0,
  lost: 0,
  half_won: 0,
  half_lost: 0,
  push: 0,
  void: 0,
  settled: 0,
  units: null,
  roi: null,
  margin: null,
  hit_rate: null,
  sample: "counts_only",
  ...patch,
});

describe("the words of the saved picks", () => {
  test("a share with its sign; a dash without a value", () => {
    setLocale("es");
    expect(plain(signedPct("0.031"))).toBe("+3,1 %");
    expect(plain(signedPct(-0.02))).toBe("−2,0 %");
    expect(signedPct(null)).toBe("—");
    setLocale("en");
    expect(signedPct("0.031")).toBe("+3.1%");
  });

  test("how the finished ones of a tally ended, the zero ones left out (won and lost always)", () => {
    setLocale("es");
    expect(countsText(tally({ total: 3, won: 2, lost: 0, pending: 1 }))).toBe(
      "2 ganados · 0 perdidos",
    );
    expect(countsText(tally({ total: 5, won: 1, lost: 1, half_won: 1, push: 2 }))).toBe(
      "1 ganado · 1 perdido · 1 medio ganado · 2 devueltos",
    );
  });

  test("what a selection was worth when its match began: the fair odds, to read beside the ones he took", () => {
    setLocale("es");
    const at = (line_value: string | null, p_close: string | null) =>
      lineValueText({ line_value, p_close });
    expect(at("0.045", "0.5464")).toBe("Al empezar valía 1,83");
    // without a value, or without the fair odds it is measured against, nothing is said
    expect(at(null, "0.5")).toBeNull();
    expect(at("0.045", null)).toBeNull();
    expect(lineValueText({})).toBeNull();
    setLocale("en");
    expect(at("-0.012", "0.5")).toBe("Worth 2.00 at kick-off");
  });

  test("an odds range reads in the reader's language", () => {
    setLocale("es");
    expect(bandLabel("lt1.5")).toBe("< 1,50");
    expect(bandLabel("5+")).toBe("5 o más");
    setLocale("en");
    expect(bandLabel("1.5-2")).toBe("1.50–2");
  });
});

describe("no streak in Mis picks (plan UX, B5: «Sin rachas»)", () => {
  test("neither language has a streak to show", () => {
    for (const lang of ["es", "en"]) {
      const text = readFileSync(
        `${import.meta.dir}/../../locales/${lang}/records.json`,
        "utf8",
      ).toLowerCase();
      expect(text.includes("streak")).toBe(false);
      expect(text.includes("racha")).toBe(false);
    }
  });
});
