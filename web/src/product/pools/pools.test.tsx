/// <reference types="bun" />
/**
 * «La polla» (UX-563), without a browser: how a round and a group are called, what a touch of «+» says, what each card tells before, during and
 * after a match, that nobody's score or name is on a page before its time, the table and the reader's place in it, what whoever made a group
 * may do, and what the link says to somebody without an account.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import type { ReactNode } from "react";
import { LiveApiError } from "@/lib/api/v1/client";
import type {
  PoolCard,
  PoolGame,
  PoolHead,
  PoolInvite,
  PoolMatch,
  PoolOption,
  PoolPeople,
  PoolRow,
  Pools,
  PoolSheet,
  PoolTable,
} from "@/lib/api/v1/types_pools";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import { GameView } from "./GamePage";
import { HomePoolView } from "./HomePool";
import { InviteView, type Visitor } from "./InvitePage";
import {
  followed,
  inviteText,
  problem,
  roundName,
  shareText,
  shut,
  splitOf,
  stepped,
  whenCloses,
  withScore,
} from "./model";
import { NewPoolForm } from "./NewPoolPage";
import { isInvitePath } from "./paths";
import { PoolGroupView } from "./PoolGroup";
import { PoolScores } from "./PoolPage";
import { PoolsView } from "./PoolsPage";
import { PoolTableView } from "./PoolTable";
import { RULES, RulesPage } from "./RulesPage";

/** Friday 12 February 2027, 12:20 in Bogotá. */
const NOW = Date.parse("2027-02-12T17:20:00Z");
const TONIGHT = "2027-02-12T23:10:00Z";

beforeEach(() => {
  setSystemTime(new Date(NOW));
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setSystemTime();
  setLocale("es");
  setTimeZone("UTC");
});

const badge = (id: number, name: string, country: string | null = null) => ({
  id,
  name,
  country,
  logo_url: null,
  flag_url: null,
});
const club = (id: number, name: string) => ({ id, name, logo_url: null });
const LIGA = badge(239, "Liga BetPlay", "Colombia");
const HEAD: PoolHead = {
  id: 12,
  name: "La polla de la oficina",
  official: false,
  mine: true,
  competition: LIGA as never,
  tournament: "Apertura",
  round: null,
  round_name: null,
  state: "open",
  predigol: true,
  people: 5,
  players: 6,
};
const match = (id: number, more: Partial<PoolMatch> = {}): PoolMatch => ({
  fixture_id: id,
  kickoff_at: TONIGHT,
  state: "ahead",
  home: club(1, "Atlético Nacional"),
  away: club(2, "Millonarios"),
  said: null,
  score: null,
  points: null,
  ...more,
});
const sheet = (matches: PoolMatch[], more: Partial<PoolSheet> = {}): PoolSheet => ({
  pool: HEAD,
  code: "abcdefghjkmn",
  rounds: [
    {
      round: "Apertura - 4",
      starts_at: TONIGHT,
      ends_at: "2027-02-14T22:28:00Z",
      matches: matches.length,
      missing: matches.filter((m) => m.state === "ahead" && !m.said).length,
      finished: 0,
    },
  ],
  round: "Apertura - 4",
  matches,
  ...more,
});
const row = (
  place: number,
  name: string,
  points: number,
  more: Partial<PoolRow> = {},
): PoolRow => ({
  place,
  name,
  me: false,
  predigol: false,
  points,
  exact: 2,
  move: "same",
  ...more,
});
const TABLE: PoolTable = {
  pool: HEAD,
  code: "abcdefghjkmn",
  rounds: 4,
  players: 3,
  rows: [
    row(1, "Laura M.", 34, { move: "up", exact: 5 }),
    row(2, "Simón", 31, { me: true, move: "up", exact: 1 }),
    row(3, "", 29, { predigol: true, move: "down" }),
  ],
  me: null,
  last: { round: "Apertura - 4", points: 7, exact: 2, place: 1 },
};

/** The words of a page, tag by tag. */
const words = (html: string): string =>
  html
    .split("<")
    .map((piece) => piece.slice(piece.indexOf(">") + 1))
    .join(" ")
    .replaceAll("&nbsp;", " ")
    .replace(/\s+/g, " ")
    .trim();
const read = async (node: ReactNode): Promise<string> => words(await renderPage(<>{node}</>));
const none = () => {};

describe("how things are called", () => {
  test("a round without the tournament the group already says it follows", () => {
    expect(roundName({ round: "Apertura - 4" }, HEAD)).toBe("Fecha 4");
    expect(roundName({ round: "Regular Season - 26" }, { ...HEAD, tournament: null })).toBe(
      "Fecha 26",
    );
    expect(roundName({ round: null }, { ...HEAD, tournament: null })).toBe("Liga BetPlay");
  });

  test("what a group follows: to the end, or one round", () => {
    expect(followed(HEAD)).toBe("Liga BetPlay · Apertura");
    expect(followed({ ...HEAD, tournament: null, round: "Regular Season - 26" })).toBe(
      "Liga BetPlay · Solo fecha 26",
    );
  });

  test("until when a score is taken, in the reader's own zone", () => {
    expect(whenCloses(TONIGHT)).toBe("hoy a las 18:10");
    expect(whenCloses("2027-02-13T18:30:00Z")).toBe("mañana a la 13:30");
    expect(whenCloses("2027-02-14T20:10:00Z")).toMatch(/^el dom.* a las 15:10$/);
    setLocale("en");
    expect(whenCloses(TONIGHT)).toBe("today at 18:10");
  });

  test("the address of an invitation, and nothing else of the module", () => {
    expect(isInvitePath("/polla/i/abcdefghjkmn")).toBe(true);
    expect(isInvitePath("/polla/i/abcdefghjkmn/")).toBe(true);
    for (const path of ["/polla", "/polla/12", "/polla/i", "/polla/i/", "/polla/i/a/b"])
      expect([path, isInvitePath(path)]).toEqual([path, false]);
  });
});

describe("a score", () => {
  test("the first touch says both sides; then one goal at a time, between nought and twenty", () => {
    expect(stepped(null, "home", 1)).toEqual({ home: 1, away: 0 });
    expect(stepped(null, "away", -1)).toEqual({ home: 0, away: 0 });
    expect(stepped({ home: 2, away: 1 }, "away", 1)).toEqual({ home: 2, away: 2 });
    expect(stepped({ home: 0, away: 1 }, "home", -1)).toEqual({ home: 0, away: 1 });
    expect(stepped({ home: 20, away: 1 }, "home", 1)).toEqual({ home: 20, away: 1 });
  });

  test("said on one page, the round says it at once and asks for one less; said again, for no less", () => {
    const before = sheet([match(1), match(2)]);
    const once = withScore(before, 1, { home: 2, away: 1 });
    expect([once.matches[0]?.said, once.rounds[0]?.missing]).toEqual([{ home: 2, away: 1 }, 1]);
    const twice = withScore(once, 1, { home: 2, away: 2 });
    expect([twice.matches[0]?.said, twice.rounds[0]?.missing]).toEqual([{ home: 2, away: 2 }, 1]);
    expect(withScore(before, 99, { home: 1, away: 0 })).toBe(before);
  });
});

describe("the round", () => {
  const draw = (s: PoolSheet) => read(<PoolScores sheet={s} onGo={none} onLate={none} />);

  test("before the matches: what is kept, what is missing, and that the others' are shown later", async () => {
    const text = await draw(sheet([match(1, { said: { home: 2, away: 1 } }), match(2)]));
    expect(text).toContain("Fecha 4");
    expect(text).toContain("Hoy 18:10 Guardado Atlético Nacional 2 Millonarios 1");
    expect(text).toContain("Falta el tuyo");
    expect(text).toContain("PrediGol también juega.");
    expect(text).toContain("se ven cuando empieza cada partido");
    expect(text).toContain("Vale el de los 90 minutos.");
  });

  test("after them: the score, the reader's and what it was worth, and the way to everybody's", async () => {
    const said = { home: 1, away: 0 };
    const html = await renderPage(
      <PoolScores
        sheet={sheet([
          match(1, { state: "finished", said, score: { home: 2, away: 1 }, points: 1 }),
          match(2, { state: "finished", score: { home: 0, away: 0 }, points: 0 }),
          match(3, { state: "live", said, score: { home: 1, away: 0 } }),
          match(4, { state: "postponed", said }),
          match(5, { state: "void", said }),
        ])}
        onGo={none}
        onLate={none}
      />,
    );
    const text = words(html);
    expect(text).toContain("Terminado Atlético Nacional 2 Millonarios 1 El tuyo: 1 – 0 +1");
    expect(text).toContain("No pusiste marcador 0 Así le fue a cada uno");
    expect(text).toContain("En juego");
    expect(text).toContain("Lo que puso cada uno");
    expect(text).toContain("El tuyo queda guardado: cuenta el día que se juegue.");
    expect(text).toContain("No cuenta");
    expect(html).toContain('href="/polla/12/1"');
    expect(html).not.toContain('href="/polla/12/4"'); // nobody's score of a match that was not played
    expect(text).not.toContain("PrediGol también juega"); // nothing left to say
  });

  test("a round without matches says it instead of an empty page", async () => {
    expect(await draw(sheet([], { rounds: [], round: null }))).toContain("Todavía no hay partidos");
  });
});

describe("the table", () => {
  const draw = (table: PoolTable) => read(<PoolTableView table={table} />);

  test("the reader is «Tú», PrediGol is itself, and the last round is the reader's", async () => {
    const text = await draw(TABLE);
    expect(text).toContain("1 Laura M. 5 exactos Subió 34 2 Tú 1 exacto Subió 31 3 PrediGol");
    expect(text).toContain("Bajó 29");
    expect(text).toContain("Tu fecha 4");
    expect(text).toContain("Compartir mi puesto");
    expect(text).not.toContain("Simón");
  });

  test("before the first result nobody has a place, nor anything to share", async () => {
    const text = await draw({
      ...TABLE,
      rounds: 0,
      rows: TABLE.rows.map((r) => ({ ...r, place: 1, points: 0, exact: 0, move: null })),
      last: null,
    });
    expect(text).toContain("Todavía no termina ningún partido.");
    expect(text).toContain("Laura M. 0 Tú 0 PrediGol 0");
    expect(text).not.toContain("Compartir");
  });

  test("far from the first ones the reader has a row of their own, and once over the page says how it ended", async () => {
    const me = row(148, "Simón", 31, { me: true });
    const far = await draw({ ...TABLE, players: 1204, rows: [TABLE.rows[0]!], me });
    expect(far).toContain("⋯ 148 Tú");
    const ended = { ...HEAD, state: "ended" as const };
    expect(await draw({ ...TABLE, pool: ended })).toContain("Terminó. Quedaste 2.º de 3.");
    expect(
      await draw({ ...TABLE, pool: ended, rows: [row(1, "Simón", 40, { me: true })] }),
    ).toContain("Terminó, y la ganaste.");
  });

  test("what is shared is the reader's own place: nobody else's name goes out", () => {
    expect(shareText(HEAD, 2, 6)).toBe(
      "Voy 2.º de 6 en «La polla de la oficina», la polla de Liga BetPlay en PrediGol.",
    );
    expect(shareText({ ...HEAD, state: "ended" }, 1, 6)).toContain("Quedé 1.º de 6");
  });
});

describe("a match, one by one", () => {
  const GAME: PoolGame = {
    pool: HEAD,
    match: match(1, { state: "finished", score: { home: 2, away: 1 } }),
    rows: [
      { name: "Laura M.", me: false, predigol: false, said: { home: 2, away: 1 }, points: 3 },
      { name: "Simón", me: true, predigol: false, said: { home: 1, away: 0 }, points: 1 },
      { name: "", me: false, predigol: true, said: { home: 1, away: 1 }, points: 0 },
      { name: "Juli", me: false, predigol: false, said: null, points: 0 },
    ],
    split: { home: 2, draw: 1, away: 0 },
  };

  test("what each one said, what it was worth and what the group said the most", async () => {
    const text = await read(<GameView game={GAME} />);
    expect(text).toContain("Laura M. 2 – 1 +3 Tú 1 – 0 +1 PrediGol 1 – 1 0 Juli No puso 0");
    expect(text).toContain("Lo que más puso el grupo Atlético Nacional 2 Empate 1");
    expect(splitOf(GAME)?.map((x) => x.key)).toEqual(["home", "draw"]);
    expect(splitOf({ ...GAME, split: { home: 0, draw: 0, away: 0 } })).toBeNull();
  });
});

describe("the group", () => {
  const people: PoolPeople = {
    pool: HEAD,
    code: "abcdefghjkmn",
    most: 50,
    people: [
      { member: 1, name: "Simón", me: true, owner: true, out: false },
      { member: 2, name: "Laura M.", me: false, owner: false, out: false },
      { member: 3, name: "Prueba Vieja", me: false, owner: false, out: true },
    ],
  };
  const draw = (group: PoolPeople) =>
    read(
      <PoolGroupView group={group} onOut={none} onNewLink={none} onClose={none} onLeave={none} />,
    );

  test("whoever made it may change its name, close it, and put somebody out and back", async () => {
    const text = await draw(people);
    expect(text).toContain("Enviar por WhatsApp");
    expect(text).toContain("2 de 50");
    expect(text).toContain("Tú La creó Laura M. Sacar");
    expect(text).toContain("Los que sacaste Prueba Vieja Dejarle volver");
    expect(text).toContain("Cambiar el nombre");
    expect(text).toContain("Cerrar la polla");
    expect(text).toContain("Cambiar el enlace");
    expect(text).not.toContain("Salir de la polla");
  });

  test("anybody else may only leave; PrediGol's own shows nobody; once over there is no link", async () => {
    const mine = { ...HEAD, mine: false };
    const guest = await draw({ ...people, pool: mine, people: people.people.slice(0, 2) });
    expect(guest).toContain("Salir de la polla");
    for (const no of ["Sacar", "Cerrar la polla", "Cambiar el nombre", "Cambiar el enlace"])
      expect(guest).not.toContain(no);
    const own = await draw({
      ...people,
      pool: { ...mine, official: true },
      most: null,
      people: [],
    });
    expect(own).toContain("Está abierta a todos los que tienen la membresía activa.");
    expect(own).not.toContain("Quiénes están");
    const over = await draw({ ...people, pool: { ...HEAD, state: "ended" } });
    expect(over).not.toContain("WhatsApp");
    expect(over).not.toContain("Cambiar el enlace");
    expect(over).toContain("Salir de la polla");
  });

  test("the message names the group and its competition, and nobody", () => {
    expect(inviteText(HEAD)).toBe(
      "Te invito a «La polla de la oficina», la polla de Liga BetPlay en PrediGol. Entra con este enlace:",
    );
  });
});

describe("the reader's groups", () => {
  const card = (more: Partial<PoolCard>): PoolCard => ({ ...HEAD, place: 2, missing: 0, ...more });
  const POOLS: Pools = {
    seen_as: "Simón",
    must_name: false,
    missing: { count: 3, first_at: TONIGHT, pool_id: 12, round: "Apertura - 4" },
    pools: [
      card({}),
      card({ id: 14, name: "Solo por la final", place: null, people: 3 }),
      card({ id: 9, name: "Finalización 2026", state: "ended", place: 1, players: 10 }),
    ],
    official: { ...HEAD, id: 1, name: "x", official: true, mine: false, code: "abcdefghjkmn" },
  };

  test("what is missing first, each with its place, PrediGol's to enter and the ones that ended apart", async () => {
    const text = await read(<PoolsView pools={POOLS} onEnter={none} />);
    expect(text).toContain("Te faltan 3 marcadores El primero cierra hoy a las 18:10. Ponerlos");
    expect(text).toContain("La polla de la oficina Liga BetPlay · Apertura 2.º de 6");
    expect(text).toContain("Solo por la final Liga BetPlay · Apertura 3 personas");
    expect(text).toContain("Abierta a todos La polla de PrediGol Liga BetPlay · Apertura Entrar");
    expect(text).toContain("Terminadas Finalización 2026 Liga BetPlay · Apertura 1.º de 10");
    expect(text).toContain("Sin plata y sin premios: solo puntos.");
  });

  test("with none, how to have one", async () => {
    const text = await read(
      <PoolsView pools={{ ...POOLS, missing: null, pools: [], official: null }} onEnter={none} />,
    );
    expect(text).toContain("Todavía no estás en ninguna");
    expect(text).toContain("Crear una polla");
  });

  test("Inicio's line: how many and until when", async () => {
    const m = POOLS.missing!;
    expect(await read(<HomePoolView m={m} />)).toBe(
      "Te faltan 3 marcadores en la polla El primero cierra hoy a las 18:10",
    );
    expect(await read(<HomePoolView m={{ ...m, count: 1 }} />)).toBe(
      "Te falta 1 marcador en la polla Cierra hoy a las 18:10",
    );
  });
});

describe("a new one", () => {
  const option = (id: number, name: string, country: string | null): PoolOption => ({
    competition: badge(id, name, country) as never,
    tournament: id === 239 ? "Apertura" : null,
    round: id === 239 ? "Apertura - 4" : "Regular Season - 26",
    starts_at: TONIGHT,
    followed: true,
  });
  const options = [
    option(239, "Liga BetPlay", "Colombia"),
    option(39, "Premier League", "England"),
    option(140, "LaLiga", "Spain"),
    option(135, "Serie A", "Italy"),
    option(71, "Serie A", "Brazil"),
    option(262, "Liga MX", "Mexico"),
  ];
  const data = { seen_as: "Simón", must_name: false, options };

  test("the reader's competitions with their country, when it starts and what it takes", async () => {
    const text = await read(<NewPoolForm data={data} onMake={none} />);
    expect(text).toContain("Liga BetPlay · Colombia");
    expect(text).toContain("Serie A · Italia Serie A · Brasil Buscar otra");
    expect(text).not.toContain("Liga MX"); // the sixth: by its name
    expect(text).toContain("Empieza hoy a las 18:10 · Fecha 4");
    expect(text).toContain("Hasta 50 personas por polla.");
    expect(text).toContain("Los demás te ven como «Simón».");
  });

  test("a name that shows their address is changed before anything else", async () => {
    const html = await renderPage(
      <NewPoolForm data={{ ...data, seen_as: "simon.p", must_name: true }} onMake={none} />,
    );
    expect(words(html)).toContain(
      "Elige con qué nombre te verán. El de ahora no se puede enseñar a los demás.",
    );
    expect(html).toMatch(/disabled=""[^>]*data-testid="pool-submit"/);
    expect(html.split("<form")).toHaveLength(2); // a form inside another one is not one: its button opened a new page
  });

  test("what went wrong, in the reader's words; what is not known, without its code", () => {
    const wrong = (code: string) => problem(new LiveApiError("conflict", 409, code, null));
    expect(wrong("name_goes_elsewhere")).toBe(
      "El nombre no puede llevar enlaces, correos ni teléfonos.",
    );
    expect(wrong("pool_full")).toContain("caben 50 personas");
    expect(wrong("something_new")).toBe("No pudimos hacerlo. Inténtalo otra vez.");
    expect(problem(new Error("boom"))).toBe("No pudimos hacerlo. Inténtalo otra vez.");
  });
});

describe("the link", () => {
  const INVITE: PoolInvite = {
    name: "La polla de la oficina",
    official: false,
    competition: LIGA as never,
    tournament: "Apertura",
    round: null,
    state: "open",
    people: 7,
    predigol: true,
    full: false,
    teams: [club(1, "Atlético Nacional"), club(2, "Millonarios"), club(3, "Junior")],
  };
  const draw = (visitor: Visitor | null, more: Partial<PoolInvite> = {}) =>
    renderPage(
      <InviteView
        invite={{ ...INVITE, ...more }}
        code="abcdefghjkmn"
        visitor={visitor}
        onEnter={none}
      />,
    );

  test("without an account: what it is, how it is played, and the way in with the address to come back to", async () => {
    const html = await draw({ kind: "nobody", free: null });
    const text = words(html);
    expect(text).toContain(
      "Te invitaron a una polla La polla de la oficina · Liga BetPlay · Apertura",
    );
    expect(text).toContain(
      "Pon tus marcadores y mídete con 7 más Y con PrediGol, que juega también.",
    );
    expect(text).toContain("Entrar con mi cuenta");
    expect(text).toContain("una cuenta de PrediGol con la membresía activa");
    expect(text).toContain("Sin plata y sin premios: solo puntos. Mayores de 18 años.");
    expect(html).toContain('href="/login?next=%2Fpolla%2Fi%2Fabcdefghjkmn"');
    expect(text).not.toContain("Entrar a la polla");
  });

  test("an account without its membership learns what it takes; a reader enters, once they have a name", async () => {
    expect(words(await draw({ kind: "limited" }))).toContain(
      "Para jugar necesitas la membresía activa. Ver mi membresía",
    );
    const reader = await draw({ kind: "reader", seenAs: "Simón", mustName: false });
    expect(words(reader)).toContain("Los demás te ven como «Simón». Cambiar Entrar a la polla");
    const unnamed = await draw({ kind: "reader", seenAs: "simon.p", mustName: true });
    expect(unnamed).toMatch(/disabled=""[^>]*data-testid="pool-enter"/);
  });

  test("while an account can be opened: that first, with its free days and the address to come back to (UX-632)", async () => {
    const html = await draw({ kind: "nobody", free: 15 });
    const text = words(html);
    expect(text).toContain("Crear mi cuenta gratis Entrar con mi cuenta");
    expect(text).toContain("Los primeros 15 días son gratis, sin tarjeta.");
    expect(text).not.toContain("con la membresía activa");
    expect(html).toContain('href="/register?next=%2Fpolla%2Fi%2Fabcdefghjkmn"');
  });

  test("full or over it says so, and there is no way in", async () => {
    expect([
      shut(INVITE),
      shut({ state: "open", full: true }),
      shut({ state: "closed", full: false }),
    ]).toEqual([null, "Esta polla ya está llena: caben 50 personas.", "Esta polla ya terminó."]);
    const text = words(await draw({ kind: "nobody", free: 15 }, { full: true }));
    expect(text).toContain("Esta polla ya está llena");
    expect(text).not.toContain("Entrar con mi cuenta");
  });
});

describe("the rules", () => {
  test("the eight of them, as the owner approved them", async () => {
    const text = await read(<RulesPage />);
    expect(RULES).toHaveLength(8);
    for (const rule of [
      "Los puntos 3 por el marcador exacto. 1 por acertar quién gana, o el empate.",
      "Qué marcador vale El de los 90 minutos con su adición, sin tiempo extra ni penales.",
      "Cuándo cierra Cada marcador, al empezar su partido. Después no se cambia.",
      "Si empatan en puntos Va primero quien tenga más exactos. Si siguen iguales, comparten el puesto.",
      "Si aplazan un partido Tu marcador queda guardado y cuenta el día que se juegue.",
      "PrediGol Juega con el marcador que ve más probable. Lo deja puesto antes de empezar, como todos.",
      "Quién te ve Solo tu nombre visible y tus marcadores, y solo quienes están en tu polla. Nunca tu correo.",
      "Los avisos Uno por fecha si te falta algún marcador, y otro cuando termina, con tu puesto. Se quitan en Perfil.",
    ])
      expect(text).toContain(rule);
  });
});
