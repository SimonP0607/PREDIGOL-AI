/// <reference types="bun" />
/**
 * Mobile UX audit (October 2026): a match in a card is home above away with every name whole - one line
 * ("Gainare Tot… 0–1 FC Gifu") cut names even at desktop widths - and the goals of each side on its own line.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { CompetitionName, CompetitionTag, Matchup, PlayerPhoto, TeamLogo, TeamName } from "./Logos";

setLocale("es");
const home = { name: "Borussia Mönchengladbach", logo: null };
const away = { name: "Deportivo Independiente Medellín", logo: null };

function names(html: string): string[] {
  return [...html.matchAll(/data-testid="team-name"[^>]*>([^<]+)</g)].map((m) => m[1] ?? "");
}

describe("Matchup", () => {
  test("home above away, each name whole: it wraps, it is never truncated", () => {
    const html = renderToStaticMarkup(<Matchup home={home} away={away} />);
    expect(names(html)).toEqual([home.name, away.name]);
    expect(html).not.toContain("truncate");
    expect(html).toContain("break-words");
  });

  test("the goals of each side on its own line, the losing side muted", () => {
    const html = renderToStaticMarkup(
      <Matchup home={home} away={away} score={{ home: 0, away: 3 }} />,
    );
    const goals = [...html.matchAll(/numeric[^"]*"[^>]*>(\d+)</g)].map((m) => m[1]);
    expect(goals).toEqual(["0", "3"]);
    expect(html).toMatch(/text-muted-foreground[^"]*"[^>]*>0</);
  });

  test("before kick-off there is no score and no 'vs' to squeeze the names", () => {
    const html = renderToStaticMarkup(<Matchup home={home} away={away} />);
    expect(html).not.toContain("numeric");
    expect(html).not.toContain(" vs ");
  });

  test("in play the goals take the live colour", () => {
    const html = renderToStaticMarkup(
      <Matchup home={home} away={away} score={{ home: 1, away: 1 }} live />,
    );
    expect((html.match(/text-primary/g) ?? []).length).toBe(2);
  });
});

describe("TeamName and CompetitionTag", () => {
  test("TeamName truncates by default (dense lists) and wraps on request (cards)", () => {
    expect(renderToStaticMarkup(<TeamName name={home.name} logo={null} />)).toContain("truncate");
    const wrapped = renderToStaticMarkup(<TeamName name={home.name} logo={null} wrap />);
    expect(wrapped).not.toContain("truncate");
    expect(wrapped).toContain(home.name);
  });

  test("UX-430: in a table under 340 px the crest gives its room to the name, and only where it is asked to", () => {
    const table = renderToStaticMarkup(<TeamName name="Middlesbrough" logo={null} wrap yields />);
    expect(table).toContain("max-[359px]:[&amp;&gt;:first-child]:hidden");
    // what goes is the crest: the name is the second of the two
    expect(table.indexOf("data-logo-fallback")).toBeLessThan(
      table.indexOf('data-testid="team-name"'),
    );
    const card = renderToStaticMarkup(<TeamName name="Middlesbrough" logo={null} wrap />);
    expect(card).not.toContain("max-[359px]");
  });

  test("UX-482: under 320 px a name of one line is read whole on two, never «Western Sydney W…»", () => {
    const line = renderToStaticMarkup(<TeamName name="Western Sydney Wanderers" logo={null} />);
    expect(line).toContain("truncate max-[319px]:whitespace-normal");
  });

  test("a competition's name is whole ('UEFA Champions Le…' at 320 px was not)", () => {
    const html = renderToStaticMarkup(<CompetitionTag name="AFC Champions League Elite" />);
    expect(html).toContain("AFC Champions League Elite");
    expect(html).not.toContain("truncate");
  });

  test("UX-475: inside a line of text a competition carries its country's flag, or the country in words", () => {
    const scots = {
      name: "Championship",
      country: "Scotland",
      flag_url: "/media/flags/gb-sct.svg",
    };
    const html = renderToStaticMarkup(<CompetitionName competition={scots} />);
    expect(html).toStartWith("Championship\u00a0<img");
    expect(html).toContain('alt="Bandera de Escocia"');
    expect(
      renderToStaticMarkup(<CompetitionName competition={{ ...scots, flag_url: null }} />),
    ).toBe("Championship · Escocia");
    expect(
      renderToStaticMarkup(
        <CompetitionName competition={{ name: "UEFA Europa League", country: "World" }} />,
      ),
    ).toBe("UEFA Europa League");
  });
});

describe("a team without a crest («Noche de partido», the system's sheet 4)", () => {
  const fallback = (html: string) => /<span[^>]*data-logo-fallback[^>]*>/.exec(html)?.[0] ?? "";

  test("is a shield with its initials - square shoulders, a round base - in the box a crest would take", () => {
    const html = renderToStaticMarkup(<TeamLogo src={null} name="Atlético Cordillera" size={28} />);
    expect(fallback(html)).toContain('data-initials="AC"');
    expect(html).toContain("width:28px;height:28px");
    expect(html).toContain("border-radius:8px 8px 14px 14px");
    expect(html).not.toContain("rounded-full");
    expect(html).toContain('aria-hidden="true"');
  });

  test("the same team has the same colour everywhere, and two teams rarely share one", () => {
    const colour = (name: string) =>
      /background-color:([^;"]+)/.exec(
        renderToStaticMarkup(<TeamLogo src={null} name={name} />),
      )?.[1];
    expect(colour("Real Altiplano")).toBe(colour("Real Altiplano"));
    expect(colour("Real Altiplano")).not.toBe(colour("Deportivo Laguna"));
  });

  test("the initials are drawn, not written: they are no part of the words of the control around them (UX-114)", () => {
    for (const html of [
      renderToStaticMarkup(<TeamLogo src={null} name="Atlético Cordillera" />),
      renderToStaticMarkup(<PlayerPhoto src={null} name="Juan Pérez" />),
    ]) {
      // the badge is an empty element: no text node inside it
      expect(html.endsWith("></span>")).toBe(true);
      expect(fallback(html)).toContain("before:content-[attr(data-initials)]");
      expect(fallback(html)).toContain('aria-hidden="true"');
    }
    const row = renderToStaticMarkup(
      <button type="button" aria-label="Quitar Liga Andina">
        <TeamLogo src={null} name="Liga Andina" />
        <span>Liga Andina</span>
      </button>,
    );
    expect(row).toContain('data-initials="LA"');
    expect(row).not.toContain(">LA<");
    expect(row).toContain("></span><span>Liga Andina</span></button>");
  });

  test("a player without a photo stays a circle", () => {
    const html = renderToStaticMarkup(<PlayerPhoto src={null} name="Juan Pérez" />);
    expect(html).toContain("rounded-full");
    expect(html).not.toContain("border-radius");
  });
});

describe("the canvas's three-letter code on a crest without a picture (E01, I01, P01)", () => {
  test("one word: its first three letters; several: the first letter of the first and two of the last", async () => {
    const { crestCode } = await import("./crestCode");
    expect(crestCode("Colombia")).toBe("COL");
    expect(crestCode("Países Bajos")).toBe("PBA");
    expect(crestCode("Unión Caribe")).toBe("UCA");
    expect(crestCode("Deportivo Laguna")).toBe("DLA");
    expect(crestCode("FC Barcelona")).toBe("BAR");
  });

  test("from 32 px the shield carries the code; a row's small crest keeps two initials", () => {
    const big = renderToStaticMarkup(<TeamLogo src={null} name="Unión Caribe" size={40} />);
    expect(big).toContain('data-initials="UCA"');
    const small = renderToStaticMarkup(<TeamLogo src={null} name="Unión Caribe" size={24} />);
    expect(small).toContain('data-initials="UC"');
  });
});

describe("the second team's name, over its own figures (UX-580)", () => {
  // reversed, the row begins on the right: «justify-end» took SC Braga to the middle of the card in «Cómo llegan los equipos»
  test("a reversed name is never pushed to the end of its row", () => {
    const src = resolve(import.meta.dir, "../..");
    const pushed: string[] = [];
    let reversed = 0;
    for (const file of new Bun.Glob("**/*.tsx").scanSync({ cwd: src })) {
      if (file.endsWith(".test.tsx")) continue;
      for (const [tag] of readFileSync(resolve(src, file), "utf8").matchAll(/<TeamName\b[^>]*>/g))
        if (/\sreverse\b/.test(tag)) {
          reversed += 1;
          if (tag.includes("justify-end")) pushed.push(file);
        }
    }
    expect(reversed).toBeGreaterThan(1);
    expect(pushed).toEqual([]);
  });
});
