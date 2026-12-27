/// <reference types="bun" />
/** Lámina J05 (UX-341, UX-345): a player's card in the line-ups - who he is, his figures of the match and what the events name him for. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type {
  LineupPlayer,
  MatchEvent,
  MatchPlayerSeason,
  PlayerLine,
  TeamLineup,
} from "@/lib/api/v1/types_center";
import { renderPage } from "./phaseFixtures";
import { Pitch } from "./Pitch";
import { PlayerCard, SeasonLine, ThisMatch } from "./PlayerSummary";
import { cardFigures, cardLines, momentsByPlayer, played, positionKey } from "./playerCard";
import { OfSide } from "@/product/shared/Women";

setLocale("es");

const line = (over: Partial<PlayerLine> = {}): PlayerLine => ({
  provider_player_id: 9,
  player_id: 90,
  side: "home",
  name: "J. Ramírez",
  minutes: 82,
  rating: "7.4",
  goals: 1,
  assists: 0,
  shots: 4,
  shots_on: 2,
  passes: 21,
  key_passes: 1,
  tackles: 0,
  yellow_cards: 0,
  red_cards: 0,
  saves: 0,
  substitute: false,
  position_played: "F",
  dribbles_attempts: 3,
  dribbles_success: 2,
  duels_total: 15,
  duels_won: 7,
  fouls_drawn: 2,
  goals_conceded: 0,
  ...over,
});

const player = (id: number, starter = true, over: Partial<LineupPlayer> = {}): LineupPlayer => ({
  provider_player_id: id,
  player_id: id,
  name: `Jugador ${id}`,
  number: id,
  position: "M",
  grid: null,
  starter,
  ...over,
});

const event = (over: Partial<MatchEvent>): MatchEvent => ({
  seq: 1,
  minute: 34,
  extra_minute: null,
  side: "home",
  player: "J. Ramírez",
  player_id: 9,
  assist: null,
  type: "Goal",
  detail: "Normal Goal",
  comments: null,
  ...over,
});

const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

const figures = (l: PlayerLine) => cardFigures(l).map((f) => `${f.key} ${f.text}`);

describe("his figures, as J05 draws them", () => {
  test("the eight of an outfield player; what came off of what he tried", () => {
    expect(figures(line())).toEqual([
      "goals 1",
      "assists 0",
      "shots 4",
      "shotsOn 2",
      "keyPasses 1",
      "dribbles 2/3",
      "duels 7/15",
      "foulsDrawn 2",
    ]);
  });

  test("the names agree with the figure: «1 gol», «4 tiros», «1 pase clave»", () => {
    const out = text(renderToStaticMarkup(<ThisMatch line={line()} />));
    for (const words of ["gol 1", "tiros 4", "pase clave 1", "faltas rec. 2", "regates 2/3"])
      expect(out).toContain(words);
    expect(text(renderToStaticMarkup(<ThisMatch line={line({ goals: 2 })} />))).toContain(
      "goles 2",
    );
  });

  test("who kept goal gets his saves and what he conceded; an assist of his is added, a zero is not", () => {
    const keeper = line({ position_played: "G", goals: 0, saves: 5, goals_conceded: 1 });
    expect(figures(keeper)).toEqual(["saves 5", "conceded 1", "passes 21", "duels 7/15"]);
    expect(figures({ ...keeper, assists: 1 })).toContain("assists 1");
  });

  test("not measured reads «—», never 0; none tried reads «0», never «0/0»", () => {
    const l = line({ shots: null, dribbles_attempts: 0, dribbles_success: 0 });
    delete (l as Partial<PlayerLine>).fouls_drawn;
    expect(figures(l)).toEqual(
      expect.arrayContaining(["shots —", "dribbles 0", "foulsDrawn —", "duels 7/15"]),
    );
  });
});

describe("his season, in the card and under the name of an absent man", () => {
  const season = (over: Partial<MatchPlayerSeason> = {}): MatchPlayerSeason => ({
    appearances: 3,
    lineups: 2,
    minutes: 214,
    goals: 1,
    assists: null,
    yellow_cards: 1,
    red_cards: 0,
    team_matches: 5,
    observed_at: "2026-12-20T18:00:00Z",
    ...over,
  });
  // a league that mostly does not tell who played (UX-385)
  const unknown = season({ appearances: null, lineups: null, minutes: null, goals: 17 });
  const under = (s: MatchPlayerSeason) => text(renderToStaticMarkup(<SeasonLine season={s} />));

  test("one goal is «1 gol»; how many he played is left out where it is not known", () => {
    expect(under(season())).toBe("Titular en 2 de 5 partidos · 1 gol");
    expect(under(unknown)).toBe("17 goles");
    expect(under(season({ goals: null }))).toBe("Titular en 2 de 5 partidos");
    // no goals is not news under the name of who is missing (UX-505)
    expect(under(season({ goals: 0 }))).toBe("Titular en 2 de 5 partidos");
    // his starts, said once: with no count of the team's matches, beside the matches he played
    expect(under(season({ team_matches: null }))).toBe("3 partidos · 2 de titular · 1 gol");
    expect(renderToStaticMarkup(<SeasonLine season={season({ ...unknown, goals: null })} />)).toBe(
      "",
    );
  });

  test("the card has the same", async () => {
    const card = async (s: MatchPlayerSeason) =>
      text(
        await renderPage(
          <PlayerCard
            heading={<p>T. Harvey</p>}
            label="T. Harvey"
            name="T. Harvey"
            season={s}
            playerId={null}
            profiles={false}
            admin={false}
          />,
          () => undefined,
        ),
      );
    const known = await card(season());
    for (const words of ["Partidos 3", "Titular 2", "Minutos 214", "Goles 1", "Tarjetas 1"])
      expect(known).toContain(words);
    const short = await card(unknown);
    expect(short).toContain("Goles 17");
    for (const word of ["Partidos", "Minutos", "Titular"]) expect(short).not.toContain(word);
  });
});

test("in a women's match the card speaks of her (UX-551)", async () => {
  const card = (side: string) =>
    renderPage(
      <OfSide side={side}>
        <PlayerCard
          heading={<p>T. Harvey</p>}
          label="T. Harvey"
          name="T. Harvey"
          position="F"
          season={null}
          playerId={null}
          profiles={false}
          admin={false}
        />
      </OfSide>,
      () => undefined,
    ).then(text);
  const hers = await card("Arsenal W");
  expect(hers).toContain("Delantera");
  expect(hers).toContain("de esta jugadora en esta competición");
  const his = await card("Arsenal");
  expect(his).toContain("Delantero");
  expect(his).toContain("de este jugador en esta competición");
});

describe("the rating of the match", () => {
  test("its own tile; «al terminar el partido» only once it is over", () => {
    const live = text(renderToStaticMarkup(<ThisMatch line={line()} />));
    expect(live).toContain("Valoración del partido 7,4");
    expect(live).not.toContain("al terminar");
    expect(text(renderToStaticMarkup(<ThisMatch line={line()} finished />))).toContain(
      "De 1 a 10, publicada al terminar el partido",
    );
  });

  test("without one there is no tile", () => {
    expect(renderToStaticMarkup(<ThisMatch line={line({ rating: null })} />)).not.toContain(
      "player-match-rating",
    );
  });
});

describe("what the events name him for", () => {
  test("each player's own, in the order of the match, with the minute", () => {
    const got = momentsByPlayer([
      event({}),
      event({ minute: 45, extra_minute: 2, type: "Card", detail: "Yellow Card" }),
      event({ minute: 70, type: "Goal", detail: "Missed Penalty" }),
      event({ minute: 82, type: "subst", detail: "Substitution 1", assist_id: 20 }),
      event({ player_id: null }),
    ]);
    expect(got.get(9)).toEqual([
      { kind: "goal", at: "34′" },
      { kind: "yellow", at: "45+2′" },
      { kind: "subOut", at: "82′" },
    ]);
    expect(got.get(20)).toEqual([{ kind: "subIn", at: "82′" }]);
    expect(got.size).toBe(2);
  });

  test("a substitute who goes off again says the two, and a man without a number is left out (UX-413)", () => {
    const got = momentsByPlayer([
      event({ minute: 24, type: "subst", player_id: 9, assist_id: 20 }),
      event({ minute: 80, type: "subst", player_id: 20, assist_id: null }),
      // an older API says nothing of who comes on
      event({ minute: 85, type: "subst", player_id: 7 }),
    ]);
    expect(got.get(20)).toEqual([
      { kind: "subIn", at: "24′" },
      { kind: "subOut", at: "80′" },
    ]);
    expect([...got.keys()]).toEqual([9, 20, 7]);
  });

  test("they read as J05 writes them", () => {
    const out = text(
      renderToStaticMarkup(
        <ThisMatch
          line={line()}
          moments={[
            { kind: "goal", at: "34′" },
            { kind: "subOut", at: "82′" },
          ]}
        />,
      ),
    );
    expect(out).toContain("Gol al 34′");
    expect(out).toContain("Salió al 82′");
  });

  test("a booking the events do not place shows without a minute, and never twice", () => {
    const booked = line({ yellow_cards: 1 });
    expect(text(renderToStaticMarkup(<ThisMatch line={booked} />))).toContain("Tarjeta amarilla");
    const once = text(
      renderToStaticMarkup(<ThisMatch line={booked} moments={[{ kind: "yellow", at: "20′" }]} />),
    );
    expect(once).toContain("Amarilla al 20′");
    expect(once).not.toContain("Tarjeta amarilla");
    expect(renderToStaticMarkup(<ThisMatch line={line()} />)).not.toContain("player-moments");
  });
});

describe("who he is", () => {
  test("his position and shirt over the name; his team, how he started and his minutes under it", () => {
    expect(cardLines({ position: "F", number: 9, team: "Cordillera", line: line() })).toEqual({
      over: "Delantero · 9",
      under: "Cordillera · titular · 82′",
    });
    expect(cardLines({ team: "Caribe", line: line({ substitute: true, minutes: 24 }) }).under).toBe(
      "Caribe · entró desde la banca · 24′",
    );
  });

  test("a substitute who never came on has his team and no match of his", () => {
    const unused = line({ minutes: null, substitute: true });
    expect(played(unused)).toBe(false);
    expect(played(line({ minutes: 0 }))).toBe(false);
    expect(cardLines({ position: "G", team: "Caribe", line: unused })).toEqual({
      over: "Arquero",
      under: "Caribe",
    });
  });

  test("the player's file names the position in English: it is said in the reader's words, or not at all", () => {
    expect(positionKey("Attacker")).toBe("forward");
    expect(positionKey("G")).toBe("goalkeeper");
    expect(positionKey("Winger")).toBeNull();
    expect(cardLines({ position: "Winger", team: null }).over).toBe("");
  });
});

describe("his marker on the pitch opens the same card", () => {
  const side = (s: "home" | "away"): TeamLineup => ({
    side: s,
    formation: "4-4-2",
    coach: null,
    players: ["1:1", "2:1", "2:2", "2:3", "2:4", "3:1", "3:2", "3:3", "3:4", "4:1", "4:2"].map(
      (grid, i) => player((s === "home" ? 100 : 200) + i, true, { grid }),
    ),
  });
  const team = (id: number, name: string) => ({ id, name, logo_url: null });
  const draw = (cards: boolean) =>
    renderToStaticMarkup(
      <Pitch
        home={side("home")}
        away={side("away")}
        teams={{ home: team(1, "Cordillera"), away: team(2, "Caribe") } as never}
        ratings={new Map()}
        cardOf={
          cards ? (p, _, marker) => <button aria-label={p.name ?? ""}>{marker}</button> : undefined
        }
      />,
    );

  test("with the cards, a named group with a button for each starter and the drawing silent inside", () => {
    const html = draw(true);
    expect(html).toMatch(/^<div role="group" aria-label="[^"]*Cordillera/);
    expect(html.match(/<button aria-label="Jugador \d+"><span aria-hidden="true"/g)?.length).toBe(
      22,
    );
  });

  test("without them it stays a drawing", () => {
    const html = draw(false);
    expect(html).toMatch(/^<div role="img"/);
    expect(html).not.toContain("<button");
  });
});
