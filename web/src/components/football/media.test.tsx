/// <reference types="bun" />
// UX-429 (SEG-039): the pictures come from predigolai.com, in five forms and no other.
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { CompetitionLogo, CountryFlag, PlayerPhoto, TeamLogo } from "./Logos";
import { mediaPath } from "./media";

const FROM = "https://media.api-sports.io";

describe("where a picture is", () => {
  test("the five forms, at the same path under /media", () => {
    for (const path of [
      "football/teams/16.png",
      "football/leagues/239.png",
      "football/players/1100.png",
      "football/coachs/7.png",
      "flags/es.svg",
      "flags/gb-eng.svg",
    ]) {
      expect(mediaPath(`${FROM}/${path}`)).toBe(`/media/${path}`);
      expect(mediaPath(`/media/${path}`)).toBe(`/media/${path}`); // the day the API names ours
    }
  });

  test("anything else is no picture of ours", () => {
    for (const url of [
      null,
      undefined,
      "",
      `${FROM}/football/venues/16.png`,
      `${FROM}/football/teams/16.svg`,
      `${FROM}/football/teams/16.png?v=2`,
      `${FROM}/football/teams/../../api/v1/auth/me`,
      `${FROM}/football/teams/abc.png`,
      `${FROM}/football/teams/0.png`,
      `${FROM}/football/teams/016.png`,
      `${FROM}/football/teams/1234567890.png`,
      `${FROM}/flags/ES.svg`,
      `${FROM}/flags/esp.svg`,
      "http://media.api-sports.io/football/teams/16.png",
      "https://media.api-sports.io.example.org/football/teams/16.png",
      "https://example.org/football/teams/16.png",
      "//media.api-sports.io/football/teams/16.png",
      "/football/teams/16.png",
      "javascript:alert(1)",
    ])
      expect(mediaPath(url)).toBeNull();
  });
});

describe("what the page asks for", () => {
  const src = (html: string) => /<img src="([^"]+)"/.exec(html)?.[1] ?? null;

  test("a crest, a badge, a photo and a flag, from our own address", () => {
    const team = <TeamLogo src={`${FROM}/football/teams/16.png`} name="Manchester City" />;
    const badge = <CompetitionLogo src={`${FROM}/football/leagues/39.png`} name="Premier League" />;
    const photo = <PlayerPhoto src={`${FROM}/football/players/1100.png`} name="E. Haaland" />;
    const flag = <CountryFlag src={`${FROM}/flags/gb-eng.svg`} name="England" />;
    expect([team, badge, photo, flag].map((x) => src(renderToStaticMarkup(x)))).toEqual([
      "/media/football/teams/16.png",
      "/media/football/leagues/39.png",
      "/media/football/players/1100.png",
      "/media/flags/gb-eng.svg",
    ]);
  });

  test("an address that is none of the five draws the initials, and no flag", () => {
    const team = renderToStaticMarkup(
      <TeamLogo src="https://example.org/a.png" name="Real Altiplano" />,
    );
    expect(team).toContain('data-initials="RA"');
    expect(team).not.toContain("<img");
    expect(renderToStaticMarkup(<CountryFlag src="https://example.org/a.svg" name="Peru" />)).toBe(
      "",
    );
  });
});
