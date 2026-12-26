/// <reference types="bun" />
/**
 * The Análisis, the centre of PrediGol's reading (UX-275): its three moments, the whole chronicle without folds, and what was
 * said before the kick-off kept as it was said. The fixtures are named and made up (see phaseFixtures).
 */
import { afterEach, beforeAll, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { AnalysisTab } from "./AnalysisTab";
import { phaseCtx, renderPage } from "./phaseFixtures";
import { tabOf } from "./useMatchTab";

setLocale("es");
afterEach(() => setLocale("es"));

describe("before the match", () => {
  let html = "";
  beforeAll(async () => {
    html = await renderPage(<AnalysisTab ctx={phaseCtx("scheduled")} />);
  });
  test("the chronicle and the whole table, no «análisis en frases» fold and no heading for the only moment there is", () => {
    expect(html).toContain('data-phase="before"');
    const reading = html.indexOf('data-testid="match-reading"');
    expect(reading).toBeGreaterThan(-1);
    expect(html.indexOf('data-testid="analysis-standings"')).toBeGreaterThan(reading);
    expect(html).not.toContain('data-testid="analysis-before"');
    expect(html).not.toContain("Contexto de competición");
    expect(html).not.toContain("Ver el análisis en frases");
    expect(html).not.toContain("<details");
    expect(html).not.toContain('data-testid="analysis-after"');
    expect(html).not.toContain('data-testid="analysis-during"');
  });
});

describe("during the match", () => {
  let html = "";
  beforeAll(async () => {
    html = await renderPage(<AnalysisTab ctx={phaseCtx("live")} />);
  });
  test("a contextual note first, then the reading as it was written before the kick-off, labelled as prior", () => {
    expect(html).toContain('data-testid="analysis-during"');
    const during = html.indexOf('data-testid="analysis-during"');
    const before = html.indexOf('data-testid="analysis-before"');
    expect(before).toBeGreaterThan(during);
    expect(html).not.toContain('data-testid="analysis-after"');
  });
});

describe("after the match", () => {
  let html = "";
  beforeAll(async () => {
    html = await renderPage(<AnalysisTab ctx={phaseCtx("finished")} />);
  });
  test("what happened comes first; the reading from before the kick-off after it, one tap away", () => {
    const after = html.indexOf('data-testid="analysis-after"');
    const before = html.indexOf('data-testid="analysis-before"');
    expect(after).toBeGreaterThan(-1);
    expect(before).toBeGreaterThan(after);
    expect(html).toContain('data-testid="analysis-before" data-open="false"');
    expect(html).toContain("Lo que escribimos antes del partido");
    expect(html).not.toContain("Ver el análisis en frases");
  });
  test("the owner's post-mortem is not drawn for a reader", () => {
    expect(html).not.toContain('data-testid="match-postmortems"');
  });
});

describe("not played", () => {
  test("only the reading that was written before it", async () => {
    const html = await renderPage(<AnalysisTab ctx={phaseCtx("postponed")} />);
    expect(html).toContain('data-testid="analysis-before"');
    expect(html).not.toContain('data-testid="analysis-after"');
    // UX-325 (Intelligence, 14-dic: Zlín–Plzeň): said as written before the postponement
    expect(html).toContain(
      "Partido aplazado: este análisis se escribió antes del aplazamiento y puede no reflejar la nueva fecha.",
    );
  });

  test("an abandoned match says when its analysis was written; a cancelled one does not keep it", async () => {
    const abandoned = await renderPage(<AnalysisTab ctx={phaseCtx("abandoned")} />);
    expect(abandoned).toContain("Partido abandonado: este análisis se escribió antes del pitido.");
    const cancelled = await renderPage(<AnalysisTab ctx={phaseCtx("cancelled")} />);
    expect(cancelled).toContain(
      "Partido cancelado: no se jugará, así que su análisis previo ya no se muestra.",
    );
    expect(cancelled).not.toContain('data-testid="match-reading"');
    expect(cancelled).not.toContain('data-testid="analysis-block"');
    expect(abandoned).toContain('data-testid="match-reading"');
  });
});

describe("the old links", () => {
  test("«#postmatch» now opens the Análisis", () => {
    expect(tabOf("postmatch")).toBe("analysis");
  });
});
