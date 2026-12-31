/// <reference types="bun" />
/**
 * What Inicio opens with on a day without picks (UX-618): a match with its forecast, how often one like it comes true, and in the last line
 * that there are none and why. In «Solo fútbol» or a pause nothing is said of picks.
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { NoPick } from "@/lib/api/v1/types_today";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { record } from "@/product/forecasts/fixtures";
import { renderPage } from "@/product/match/phaseFixtures";
import { DayMatchHero } from "./DayMatchHero";
import type { DayMatch } from "./dayMatch";

setLocale("es");
setTimeZone("America/Bogota");
afterEach(() => {
  setLocale("es");
  setTimeZone("UTC");
});

const OF: DayMatch = {
  match: {
    fixture_id: 33068,
    kickoff_at: "2026-12-31T17:00:00Z",
    competition: { id: 173, name: "Pro League", country: "Saudi-Arabia", logo_url: null },
    home: { id: 1, name: "Local Uno", logo_url: null },
    away: { id: 2, name: "Visita Dos", logo_url: null },
  } as never,
  forecast: {
    home: 0.638,
    draw: 0.203,
    away: 0.159,
    top: "home",
    topPercent: 64,
    preliminary: false,
  },
  stakes:
    "Local Uno pelea por entrar a la Liga de Campeones de Asia; Visita Dos, por no descender.",
  when: "today",
  why: null,
};
const none = (over: Partial<NoPick> = {}): NoPick => ({
  day: "2026-12-31",
  state: "none",
  stage: "value",
  reason: "non_positive_ev",
  matches: 26,
  ...over,
});
const reader = (client: QueryClient) => {
  client.setQueryData(["auth", "me"], { id: 1, role: "USER", transparency: true });
  client.setQueryData(live.transparency(undefined).queryKey, {
    status: "ok",
    data: record(),
    reason: null,
    meta: {},
  });
};
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

test("who plays, when, what for and the three outcomes; how often one like it comes true; and the ways on", async () => {
  setTimeZone("America/Bogota");
  const html = await renderPage(<DayMatchHero of={OF} noPick={none()} />, reader);
  const said = words(html);
  expect(said).toContain("El partido de hoy");
  expect(said).toContain("Local Uno pelea por entrar");
  expect(said).toContain("64 % Local Uno 20 % Empate 16 % Visita Dos");
  expect(said).toContain("De cada 100 pronósticos como este se cumplen 63.");
  expect(html).toContain('href="/matches/33068"');
  expect(html).toContain('href="/picks"');
  expect(html.match(/data-top="true"/g)).toHaveLength(1);
});

test("that there are no picks is the last line, once, with why behind it; while the day is looked at, that", async () => {
  const html = await renderPage(<DayMatchHero of={OF} noPick={none()} />, reader);
  expect(words(html).match(/no hay picks/gi)).toHaveLength(1);
  const line = html.slice(html.indexOf('data-testid="home-hero-picks"'));
  expect(words(`<${line}`)).toStartWith("Hoy no hay picks. Por qué Ninguna cuota pagaba más");
  const looking = words(
    await renderPage(<DayMatchHero of={OF} noPick={none({ state: "reviewing" })} />, reader),
  );
  expect(looking).toContain("Estamos revisando los partidos de hoy.");
  expect(looking).not.toContain("Hoy no hay picks");
  // why is not known, and it is not guessed
  expect(words(await renderPage(<DayMatchHero of={OF} noPick={null} />, reader))).toContain(
    "No pudimos cargar el motivo.",
  );
});

test("in «solo fútbol» or a pause the match and its forecast, and not a word of picks", async () => {
  const html = await renderPage(<DayMatchHero of={OF} noPick={null} picks={false} />, (client) =>
    client.setQueryData(["auth", "me"], {
      id: 1,
      role: "USER",
      transparency: true,
      wellbeing: { available: true, active: true },
    }),
  );
  expect(words(html)).toContain("64 % Local Uno");
  expect(words(html)).not.toMatch(/\bpicks?\b|cuota/i);
  expect(html).not.toContain('href="/picks"');
  expect(html).not.toContain('data-testid="home-hero-often"');
});

test("with the record closed, nothing is said of how often; the team they follow says why it is there", async () => {
  const why = { kind: "team" as const, names: ["Local Uno"] };
  const html = await renderPage(<DayMatchHero of={{ ...OF, why }} noPick={none()} />, (client) =>
    client.setQueryData(["auth", "me"], { id: 1, role: "USER", transparency: false }),
  );
  expect(html).not.toContain('data-testid="home-hero-often"');
  expect(words(html)).toContain("Sigues a Local Uno");
  const tomorrow = await renderPage(
    <DayMatchHero of={{ ...OF, when: "tomorrow" }} noPick={none()} />,
  );
  expect(words(tomorrow)).toContain("El partido de mañana");
});
