/// <reference types="bun" />
/** UX-551: in a women's side the page speaks of women. */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale, t } from "@/lib/i18n";
import { t as player } from "@/product/teams/profileText";
import { t as club } from "@/product/teams/teamTableText";
import { t as extras } from "@/product/teams/stats/playerText";
import { t as league } from "@/product/competitions/text";
import { injuryLabel } from "@/product/shared/injury";
import { t as sheet } from "@/product/shared/matchSheetsText";
import sheets from "@/locales/es/matchsheets.json";
import { ofWomen, womenSide } from "./feminine";

afterEach(() => setLocale("es"));

test("a women's side by its name, as it is stored or as the page says it", () => {
  for (const name of [
    "Arsenal W",
    "Arsenal Femenino",
    "Arsenal Women",
    "Alemania Femenina",
    "Germany W U17",
    "Barcelona Femenino Sub-19",
  ])
    expect(womenSide(name)).toBe(true);
  for (const name of ["Arsenal", "West Ham", "Chelsea U21", "KW Wolves", "Women FC", "", null])
    expect(womenSide(name)).toBe(false);
});

describe("a text about them", () => {
  const said = (text: string) => ofWomen(text, true);

  test("every word that changes, as each page writes it", () => {
    setLocale("es");
    const words: [string, string][] = [
      [player("playerprofile.position.Goalkeeper"), "Arquera"],
      [player("playerprofile.position.Attacker"), "Delantera"],
      [player("playerprofile.position.Defender"), "Defensa"],
      [player("playerprofile.position.Midfielder"), "Mediocampista"],
      [player("playerprofile.compare"), "Comparar con otra jugadora"],
      [player("playerprofile.sheet.captain"), "capitana"],
      [t("profiles.positions.Goalkeeper"), "Arqueras"],
      [t("profiles.positions.Attacker"), "Delanteras"],
      [t("profiles.positions.Other"), "Otras"],
      [t("match.absences.key.keeper"), "Arquera titular"],
      [t("match.absences.key.scorer"), "Goleadora"],
      [t("match.news.kind.lineup.available"), "Convocada"],
      [t("match.news.kind.injury.available"), "Recuperada"],
      [t("match.analysis.brief.status.suspended"), "sancionada"],
      [club("teamtable.state.sancionado"), "Sancionada"],
      [club("teamtable.squad.count", { n: 24 }), "24 jugadoras"],
      [club("teamtable.absences.hint"), "Toca una jugadora para ver el motivo."],
      [sheet("matchsheets.nextMatch.state.disponible"), "Apta"],
      [
        sheet("matchsheets.availability.historyNone"),
        "No hay lesiones ni bajas registradas de esta jugadora.",
      ],
      [extras("players.title"), "Datos nuevos de la jugadora"],
      [t("playerprofile.tabsLabel"), "Secciones de la jugadora"],
      [t("match.events.unknownPlayer"), "Jugadora sin identificar"],
      [league("competitions.leaders.kind.topscorers"), "Goleadoras"],
    ];
    expect(words.map(([text]) => said(text))).toEqual(words.map(([, as]) => as));
  });

  test("of what keeps a player out, only what is said of her; «un dedo» stays a finger", () => {
    setLocale("es");
    const all = [...Object.values(sheets.injury.word), ...Object.values(sheets.injury.at)];
    expect(all.length).toBeGreaterThan(40);
    expect(all.filter((text) => said(text) !== text).map(said)).toEqual(["Sancionada", "Inactiva"]);
    expect(said(injuryLabel("Suspended") ?? "")).toBe("Sancionada");
    expect(said(injuryLabel("Finger Injury") ?? "")).toBe("Lesión en un dedo de la mano");
  });

  test("of a men's side, and in English, the text itself", () => {
    setLocale("es");
    expect(ofWomen("Delantero", false)).toBe("Delantero");
    setLocale("en");
    expect(said(player("playerprofile.position.Attacker"))).toBe(
      player("playerprofile.position.Attacker"),
    );
  });
});
