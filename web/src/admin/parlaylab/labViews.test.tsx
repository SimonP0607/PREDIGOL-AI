/// <reference types="bun" />
/**
 * The parlay laboratory (Intelligence IA-258/IA-260), read from the owner's own synthetic examples of the contract: the effective sample
 * is always there and says «muestra insuficiente» under the minimum; a combination without joint probability never gets one; the return is
 * labelled hypothetical each time; nothing is sorted by performance; the reliability diagram draws only bins with settled combinations;
 * and every word of the laboratory is in both languages.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale, hasKey } from "@/lib/i18n";
import type {
  LabCalibration,
  LabComboDetail,
  LabCombos,
  LabGeneration,
  LabLearning,
  LabPatterns,
  LabResults,
  LabSample,
} from "@/lib/api/v1/types_parlaylab";
import { PARLAY_LAB_CATALOG } from "./labText";
import { Funnel } from "./GenerationTab";
import { GroupCard } from "./SummaryTab";
import { SampleCard } from "./SampleCard";
import { Reliability, axisMax } from "./Reliability";
import { Evolution } from "./LearningTab";
import { LAB_TABS } from "./ParlayLabPage";
import {
  groupInsufficient,
  isInsufficient,
  jointText,
  keyParts,
  methodName,
  noDataReason,
  ppText,
  unitsText,
} from "./labFormat";

beforeEach(() => setLocale("es"));
afterEach(() => setLocale("es"));

const DIR = join(import.meta.dir, "../../../../backend/docs/owner/ejemplos_laboratorio_parlays");
const example = <T,>(name: string): T =>
  (JSON.parse(readFileSync(join(DIR, `${name}.json`), "utf8")) as { data: T }).data;
const plain = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");

describe("the effective sample", () => {
  const sample = example<LabPatterns>("patterns").sample as LabSample;

  test("is on the page with its five figures and says «muestra insuficiente» under 100 settled", () => {
    const html = renderToStaticMarkup(<SampleCard sample={sample} min={100} settled={3} />);
    const text = plain(html);
    expect(html).toContain('data-testid="lab-sample"');
    expect(html).toContain('data-testid="lab-sample-insufficient"');
    expect(text).toContain("Muestra insuficiente");
    for (const label of [
      "Combinaciones",
      "Selecciones distintas",
      "Partidos distintos",
      "Grupos independientes",
      "Grupos liquidados",
    ])
      expect(text).toContain(label);
    expect(text).toContain("3 liquidadas de 100 mínimas");
  });

  test("with no report yet it still shows the card, with dashes and no invented figure", () => {
    const html = renderToStaticMarkup(<SampleCard sample={undefined} min={100} settled={0} />);
    expect(html).toContain('data-testid="lab-sample"');
    expect(plain(html)).toContain("—");
  });

  test("100 settled is enough: no insufficiency line", () => {
    const html = renderToStaticMarkup(
      <SampleCard sample={{ ...sample, settled_combinations: 100 }} min={100} settled={100} />,
    );
    expect(html).not.toContain("lab-sample-insufficient");
    expect(isInsufficient(99)).toBe(true);
    expect(isInsufficient(100)).toBe(false);
  });
});

describe("groups of the evaluation", () => {
  const ev = example<LabResults>("results").evaluation!;

  test("every group of the example is insufficient, labelled, and its return is hypothetical", () => {
    for (const g of ev.groups) {
      expect(groupInsufficient(g, ev.min_settled)).toBe(true);
      const html = renderToStaticMarkup(<GroupCard g={g} min={ev.min_settled} />);
      const text = plain(html);
      expect(text).toContain("Muestra insuficiente");
      expect(text).toContain("Retorno hipotético por unidad nominal");
    }
  });

  test("the key parts keep eligible and exploratory apart, in a fixed order", () => {
    const parts = keyParts(ev.groups[0]!.key);
    expect(parts[0]).toBe("Exploratoria");
    expect(keyParts(ev.groups[1]!.key)[0]).toBe("Elegible");
    expect(keyParts({ all: true })).toEqual(["Todas las combinaciones"]);
  });

  test("the return is in nominal units, never a percentage or a currency", () => {
    expect(unitsText(0.7633)).toMatch(/^\+0[.,]76 u$/);
    expect(unitsText(-1)).toMatch(/^−1[.,]00 u$/);
    expect(unitsText(null)).toBe("—");
    expect(ppText(-8.33)).toMatch(/^−8[.,]3 pp$/);
  });
});

describe("the joint probability", () => {
  test("a combination without one never gets one made up", () => {
    expect(jointText(0.25, "product_independent")).not.toBeNull();
    expect(jointText(0.25, "not_computed")).toBeNull();
    expect(jointText(null, "product_independent")).toBeNull();
    expect(methodName("not_computed")).toBe("No calculada");
  });

  test("the list of combinations has no combination sorted by performance in the page's source", () => {
    for (const f of readdirSync(import.meta.dir).filter(
      (n) => /\.tsx?$/.test(n) && !n.includes("test"),
    )) {
      const src = readFileSync(join(import.meta.dir, f), "utf8");
      const sorts = src.match(/\.sort\(/g) ?? [];
      // The only sort of the laboratory is the evolution chart's, by day (a date, not a result).
      if (f === "LearningTab.tsx") expect(sorts.length).toBe(1);
      else expect(sorts.length).toBe(0);
    }
    const combos = example<LabCombos>("combos");
    expect(combos.items[0]!.p_joint_method).toBe("product_independent");
  });
});

describe("charts", () => {
  const cal = example<LabCalibration>("calibration");

  test("the reliability diagram draws only the bins with settled combinations", () => {
    const html = renderToStaticMarkup(<Reliability bins={cal.bins!} maxOptimismPp={2} />);
    expect(html).toContain('role="img"');
    expect((html.match(/lab-reliability-point/g) ?? []).length).toBe(1);
    expect(plain(html)).toContain("Banda de optimismo de 2 puntos");
  });

  test("an empty calibration still draws the axes and no point", () => {
    const bins = cal.bins!.map((b) => ({ ...b, n: 0, hit_rate: null, p_joint_mean: null }));
    const html = renderToStaticMarkup(<Reliability bins={bins} maxOptimismPp={2} />);
    expect(html).not.toContain("lab-reliability-point");
    expect(axisMax(bins)).toBe(0.1);
  });

  test("the funnel of a wave has its five rows", () => {
    const w = example<LabGeneration>("generation").waves[0]!;
    const html = renderToStaticMarkup(<Funnel w={w} />);
    expect((html.match(/<li/g) ?? []).length).toBe(5);
  });

  test("the evolution chart has a described image and both series", () => {
    const history = example<LabLearning>("learning").history!;
    const html = renderToStaticMarkup(<Evolution points={history} />);
    expect(html).toContain('role="img"');
    expect(plain(html)).toContain("Registradas");
    expect(plain(html)).toContain("Liquidadas");
  });
});

describe("the contract's examples are read as they are", () => {
  test("every example is the synthetic one and carries the read contract's version", () => {
    for (const name of readdirSync(DIR).filter((n) => n.endsWith(".json"))) {
      const j = JSON.parse(readFileSync(join(DIR, name), "utf8")) as {
        synthetic: boolean;
        data: { version?: string; combo?: unknown };
      };
      expect(j.synthetic).toBe(true);
      if (name !== "experiments.json")
        expect(j.data.version ?? "parlay-lab-read-v1").toBe("parlay-lab-read-v1");
    }
  });

  test("a combination's detail has legs, dependence by pair and its settlement", () => {
    const d = example<LabComboDetail>("combo");
    expect(d.legs!.length).toBeGreaterThan(0);
    expect(d.combo!.dependence[0]!.pair.length).toBeGreaterThan(0);
    expect(d.settlement!.result).toBe("won");
  });

  test("the reasons of an empty block are read from either shape the server uses", () => {
    expect(noDataReason("sin_datos")).toBe("sin_datos");
    expect(noDataReason({ reason: "apagado" })).toBe("apagado");
    expect(noDataReason(null, "r")).toBe("r");
  });
});

describe("the words", () => {
  test("every tab and every key of the laboratory is in Spanish and English, with the same placeholders", () => {
    const flat = (o: unknown, p = ""): Record<string, string> =>
      Object.entries(o as Record<string, unknown>).reduce<Record<string, string>>((acc, [k, v]) => {
        const key = p ? `${p}.${k}` : k;
        return typeof v === "string" ? { ...acc, [key]: v } : { ...acc, ...flat(v, key) };
      }, {});
    const es = flat(PARLAY_LAB_CATALOG.es);
    const en = flat(PARLAY_LAB_CATALOG.en);
    expect(Object.keys(en).sort()).toEqual(Object.keys(es).sort());
    const vars = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join();
    for (const k of Object.keys(es)) expect(vars(en[k]!)).toBe(vars(es[k]!));
    for (const tab of LAB_TABS) expect(hasKey(`parlaylab.tabs.${tab}`, "es")).toBe(true);
    expect(es["tabs.learning"]).toBe("Aprendizaje del laboratorio");
  });

  test("the nav entry exists in both languages", () => {
    expect(hasKey("admin.nav.parlays", "es")).toBe(true);
    expect(hasKey("admin.nav.parlays", "en")).toBe(true);
  });
});

describe("band names", () => {
  test("every band of the contract is named, never shown as a key", async () => {
    const { bandName } = await import("./labFormat");
    for (const b of ["lt2_5", "2_5_to_5", "5_to_10", "10_to_25", "ge25"])
      expect(bandName(b)).not.toContain("parlaylab.");
    expect(bandName("2_5_to_5")).toBe("Cuota 2,5–5");
  });
});
