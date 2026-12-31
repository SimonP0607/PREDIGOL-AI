/// <reference types="bun" />
// UX-429 (SEG-039): the pictures come from predigolai.com, in five forms and no other.
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { CompetitionLogo, CountryFlag, PlayerPhoto, TeamLogo } from "./Logos";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { lightFlag, listed, mediaPath } from "./media";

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

// UX-610: a flag is drawn 9 to 13 points high, and the server's weighed up to 185 KB.
describe("the light flags", () => {
  const FOLDER = join(import.meta.dir, "../../../public/flags-1");
  const flags = readdirSync(FOLDER).filter((name) => name.endsWith(".png"));

  test("a flag has its light copy; a crest, a badge or a photo stay where they are", () => {
    expect(lightFlag("/media/flags/rs.svg")).toBe("/flags-1/rs.png");
    expect(lightFlag("/media/flags/gb-eng.svg")).toBe("/flags-1/gb-eng.png");
    for (const path of ["football/teams/16.png", "football/leagues/239.png"])
      expect(lightFlag(`/media/${path}`)).toBe(`/media/${path}`);
  });

  test("the four of the United Kingdom, Kosovo and every country of the leagues we carry are there", () => {
    const codes =
      "ae al am ar at au az ba be bg bo br by ca ch ci cl cn co cr cy cz de dk do dz ec ee eg es fi fo fr gb gb-eng gb-nir gb-sct gb-wls ge gh gr gt hk hn hr hu id ie il in iq ir is it jm jo jp ke kr kw kz lt lu lv ma md me mk mt mx my ng ni nl no nz pa pe pl pt py qa ro rs ru sa se sg si sk sm sn sv th tn tr tt ua us uy uz ve vn xk za";
    const missing = codes.split(" ").filter((code) => !flags.includes(`${code}.png`));
    expect(missing).toEqual([]);
  });

  test("each one is a picture of 64 x 48 that weighs next to nothing", () => {
    expect(flags.length).toBeGreaterThan(250);
    for (const name of flags) {
      expect(name).toMatch(/^[a-z]{2}(-[a-z]{2,3})?\.png$/);
      const file = readFileSync(join(FOLDER, name));
      expect([name, file.readUInt32BE(16), file.readUInt32BE(20)]).toEqual([name, 64, 48]);
      expect(file.length).toBeLessThan(2200);
    }
  });

  test("their licence travels with them, and a browser asks for each one once", () => {
    expect(readFileSync(join(FOLDER, "LICENSE.txt"), "utf8")).toContain("The MIT License");
    const config = readFileSync(join(import.meta.dir, "../../../vite.config.ts"), "utf8");
    expect(config).toContain(
      '"/flags-1/**": { headers: { "cache-control": "public, max-age=31536000, immutable" } }',
    );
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
      "/media/football/teams/16.s.png",
      "/media/football/leagues/39.s.png",
      "/media/football/players/1100.png",
      "/flags-1/gb-eng.png",
    ]);
  });

  // UX-611: the small one up to 24 points, the whole one from there on
  test("a list takes the small crest; a card and a header, the whole one", () => {
    const at = (size: number) => [
      src(
        renderToStaticMarkup(
          <TeamLogo src={`${FROM}/football/teams/16.png`} name="A" size={size} />,
        ),
      ),
      src(
        renderToStaticMarkup(
          <CompetitionLogo src={`${FROM}/football/leagues/39.png`} name="B" size={size} />,
        ),
      ),
    ];
    for (const size of [12, 18, 24])
      expect(at(size)).toEqual([
        "/media/football/teams/16.s.png",
        "/media/football/leagues/39.s.png",
      ]);
    for (const size of [26, 44, 64])
      expect(at(size)).toEqual(["/media/football/teams/16.png", "/media/football/leagues/39.png"]);
    expect(listed(18)?.("/media/football/players/7.png")).toBe("/media/football/players/7.png");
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
