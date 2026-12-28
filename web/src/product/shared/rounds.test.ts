import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchSummary, RoundName } from "@/lib/api/v1/types";
import { matchTitle } from "@/product/match/calendar";
import { matchHead } from "@/product/teams/matchHead";
import { matchRound, ofTournament, roundLabel, stageLabel, tableLabel } from "./rounds";

afterEach(() => setLocale("es"));

/** The provider's own names of its tables, as they were on 22-dec-2026. */
describe("IA-510: a table's name in the reader's words", () => {
  test("the league's name in front goes: «Primera Division: Tabla Anual» is the page's own league", () => {
    expect(tableLabel("Primera Division: Tabla Anual")).toBe("Tabla Anual");
    expect(tableLabel("Primera B: Tabla Anual")).toBe("Tabla Anual");
    expect(tableLabel("Primera: Promedios")).toBe("Promedios");
    expect(tableLabel("Primera Division: Clausura - Quadrangular")).toBe("Clausura · Cuadrangular");
    expect(tableLabel("Liga Pro: Relegation Group")).toBe("Grupo por la permanencia");
    expect(tableLabel("Champions League Women: League phase")).toBe("Fase liga");
    expect(tableLabel("Eerste Divisie: Period 1")).toBe("Periodo 1");
  });

  test("with a comma or a season too", () => {
    expect(tableLabel("Premiership , Relegation Round")).toBe("Ronda por la permanencia");
    expect(tableLabel("1. Division , Promotion Round")).toBe("Ronda por el ascenso");
    expect(tableLabel("Primera A, Clausura 2025, Group A")).toBe("Clausura · Grupo A");
    expect(tableLabel("CONMEBOL Libertadores 2025, Group H")).toBe("Grupo H");
    expect(tableLabel("Veikkausliiga 2025")).toBe("Veikkausliiga");
  });

  test("the groups, the conferences and the regions", () => {
    expect(tableLabel("Groups - Group A")).toBe("Grupo A");
    expect(tableLabel("Eastern Conference")).toBe("Conferencia Este");
    expect(tableLabel("West Region")).toBe("Región Oeste");
    expect(stageLabel("Northern")).toBe("Zona Norte");
    expect(tableLabel("Ranking of third-placed teams")).toBe("Clasificación de los terceros");
    setLocale("en");
    expect(tableLabel("Eastern Conference")).toBe("Eastern Conference");
    expect(tableLabel("Premiership , Relegation Round")).toBe("Relegation round");
  });

  test("a name that is only the league's stays, and a women's league keeps that it is one", () => {
    expect(tableLabel("Premier League")).toBe("Premier League");
    expect(tableLabel("1. Division")).toBe("1. Division");
    expect(tableLabel("Serie A, Women")).toBe("Serie A, Women");
  });
});

/** What the calendars of the followed competitions still said in English: the 139 rounds of the last fourteen months were read. */
describe("IA-510: a round in the reader's words", () => {
  test("the qualifying rounds, as each confederation names them", () => {
    expect(roundLabel("Qualification Round 1")).toBe("Ronda previa 1");
    expect(roundLabel("2nd Qualifying Round")).toBe("Ronda previa 2");
    expect(roundLabel("1st Qualifying Round - Semi-Finals")).toBe("Ronda previa 1 · Semifinales");
    expect(roundLabel("Preliminary")).toBe("Ronda preliminar");
    expect(roundLabel("Final Round - 6")).toBe("Ronda final · Fecha 6");
  });

  test("the play-offs and the places", () => {
    expect(roundLabel("Promotion Play-offs - Semi-finals")).toBe(
      "Play-offs de ascenso · Semifinales",
    );
    expect(roundLabel("Relegation - Final")).toBe("Permanencia · Final");
    expect(roundLabel("Apertura - Play-In Semi-finals")).toBe("Apertura · Semifinales del play-in");
    expect(roundLabel("Third place")).toBe("Tercer puesto");
    expect(roundLabel("3rd place")).toBe("Tercer puesto");
    expect(roundLabel("11th place")).toBe("Por el 11.º puesto");
  });

  test("a group is told once: not again beside a competition that is that group (UX-555)", () => {
    expect(tableLabel("Serie C: Girone A")).toBe("Grupo A");
    expect(tableLabel("Segunda B:  Group 2")).toBe("Grupo 2");
    expect(roundLabel("Girone A - 20", "Serie C · Grupo A")).toBe("Fecha 20");
    expect(roundLabel("Group 1 - 18", "Primera Federación · Grupo 1")).toBe("Fecha 18");
    // where the competition is not that group, it is said
    expect(roundLabel("Girone B - 3", "Serie C")).toBe("Grupo B · Fecha 3");
    expect(roundLabel("Group A - 2", "Copa Libertadores")).toBe("Grupo A · Fecha 2");
  });

  test("a table of one of the year's tournaments (UX-555)", () => {
    expect(ofTournament("Apertura")).toBe(true);
    expect(ofTournament("Primera Division: Clausura")).toBe(true);
    expect(ofTournament("Regular Season")).toBe(false);
    expect(ofTournament("Serie C: Girone A")).toBe(false);
  });

  test("the two play-offs of the women's league of Belgium (UX-555)", () => {
    expect(roundLabel("Winners Stage - 2")).toBe("Play-off por el título · Fecha 2");
    expect(roundLabel("Losers Stage")).toBe("Segundo play-off");
  });

  test("a stage that is only the competition's name is not told beside it", () => {
    expect(roundLabel("Caf Confederation Cup - 4", "CAF Confederation Cup")).toBe("Fecha 4");
    expect(roundLabel("National League North - 22", "National League - North")).toBe("Fecha 22");
    expect(roundLabel("Round - 3")).toBe("Fecha 3");
    expect(roundLabel("Apertura - 4", "Liga MX")).toBe("Apertura · Fecha 4");
  });

  test("and in English", () => {
    setLocale("en");
    expect(roundLabel("Qualification Round 1")).toBe("Qualifying round 1");
    expect(roundLabel("11th place")).toBe("Match for place 11");
    expect(roundLabel("Promotion Play-offs - Final")).toBe("Promotion play-offs · Final");
  });
});

const PLAYOFF: RoundName = {
  es: "Final del playoff de ascenso",
  en: "Final of the promotion play-offs",
  decides_es: "una plaza en la Premier League la próxima temporada",
  decides_en: "a place in the Premier League next season",
};

/** A match's round is called what its competition's rules call it when the provider's label is not its name. */
describe("IA-504: the round of a match", () => {
  test("the name of the rules, in the reader's language, instead of the provider's label", () => {
    setLocale("en");
    expect(matchRound({ round: "Final", round_name: PLAYOFF })).toBe(PLAYOFF.en);
    setLocale("es");
    expect(matchRound({ round: "Final", round_name: PLAYOFF })).toBe(PLAYOFF.es);
  });

  test("a label that says it is read as before, also from an API that does not send the name", () => {
    expect(matchRound({ round: "Final", round_name: null })).toBe("Final");
    expect(matchRound({ round: "Regular Season - 17" })).toBe("Fecha 17");
    expect(matchRound({ round: null })).toBeNull();
  });

  test("in the team's calendar and over its next match", () => {
    expect(matchTitle({ competition: "Championship", round: "Final", round_name: PLAYOFF })).toBe(
      "Championship · Final del playoff de ascenso",
    );
    const m = { competition: { name: "Championship" }, round: "Final", round_name: PLAYOFF };
    expect(matchHead(m as unknown as MatchSummary)).toBe(
      "Championship · Final del playoff de ascenso",
    );
  });
});
