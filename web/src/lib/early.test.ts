// UX-609: what a page shows is asked for by the page itself, with the same addresses its app would ask for, and taken once.
import { afterEach, describe, expect, test } from "bun:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { frameOf, type Reader } from "@/components/layout/gate";
import { Splash } from "@/components/layout/Splash";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import { fetchDay } from "@/product/matches/query";
import { competitionApi } from "@/product/competitions/api";
import { stories } from "@/product/news/storiesApi";
import { MAIN_MARKETS } from "@/product/odds/board/model";
import { DAY_ROWS } from "@/product/odds/board/state";
import { boardParams } from "@/product/odds/data/apiData";
import { clubProfileApi } from "@/product/teams/clubProfile";
import { playerNextApi } from "@/product/teams/playerNext";
import { ALL_LIMIT } from "@/product/teams/playerSheet";
import { dayBounds, setTimeZone, todayKey } from "@/lib/time";
import { forgetEarly, opensFor, READER_KEY, takeEarly } from "./early";
import { EARLY_SCRIPT, FIRST_ASKED, FRAME_ASKED, NOT_FRAMED } from "./earlyScript";
import { firstInHead } from "./firstInHead";

const ORIGIN = "https://predigolai.com";
const real = {
  fetch: globalThis.fetch,
  window: (globalThis as { window?: unknown }).window,
};
type Asked = { at: number; asked: Record<string, Promise<Response | null>> };

/** Runs the script of the head at this address and gives back what it asked for, without the API's own prefix. */
function run(
  address: string,
  {
    reader = true,
    shadow = false,
    window = {} as { __early?: Asked },
    html = new Map<string, string>(),
  } = {},
): string[] {
  const asked: string[] = [];
  const store = (value: string | null) => ({ getItem: () => value });
  const url = new URL(address, ORIGIN);
  new Function(
    "window",
    "document",
    "location",
    "localStorage",
    "sessionStorage",
    "fetch",
    EARLY_SCRIPT,
  )(
    window,
    { documentElement: { setAttribute: (name: string, value: string) => html.set(name, value) } },
    { origin: ORIGIN, pathname: url.pathname, search: url.search },
    store(reader ? "1" : null),
    store(shadow ? "1" : null),
    (to: string) => {
      asked.push(to.replace(`${ORIGIN}/api/v1`, ""));
      return Promise.resolve(new Response("{}"));
    },
  );
  expect(Object.keys(window.__early!.asked)).toHaveLength(asked.length);
  return asked;
}

afterEach(() => {
  globalThis.fetch = real.fetch;
  delete (globalThis as { __early?: unknown }).__early;
  if (real.window === undefined) delete (globalThis as { window?: unknown }).window;
  else (globalThis as { window?: unknown }).window = real.window;
  setTimeZone("America/Bogota");
});

describe("what the head of a page asks for", () => {
  test("who is reading, the first answers of that page and what frames it", () => {
    expect(run("/home")).toEqual([
      "/auth/me",
      "/home",
      "/today",
      "/today/news",
      "/me/today",
      "/daily",
      ...FRAME_ASKED,
    ]);
    expect(run("/matches/7209762?tab=analysis")).toContain("/matches/7209762/center");
    expect(run("/teams/529")).toContain("/teams/529/profile");
    expect(run("/players/4168")).toContain("/players/4168/matches?scope=all&limit=20");
    expect(run("/players/4168?tab=career")).toEqual(["/auth/me", "/players/4168", ...FRAME_ASKED]);
  });

  test("only who is reading: nobody has signed in here, the owner looks at the evaluation, or the page is another", () => {
    expect(run("/home", { reader: false })).toEqual(["/auth/me"]);
    expect(run("/home", { shadow: true })).toEqual(["/auth/me"]);
    expect(run("/legal/privacy")).toEqual(["/auth/me"]);
    // a list with something chosen asks for other addresses
    expect(run("/matches?day=2026-12-31")).toEqual(["/auth/me"]);
    expect(run("/matches/7209762x")).toEqual(["/auth/me"]);
  });

  test("from inside the app, the first answers of the page the reader goes to, without what the app already has", () => {
    const window: { __early?: Asked } = {};
    run("/home", { window });
    const early = window.__early as Asked & { open: (address: string, inside: boolean) => void };
    const ORIGIN_API = `${ORIGIN}/api/v1`;
    early.open("/matches/7?m=x", true);
    expect(Object.keys(early.asked)).toContain(`${ORIGIN_API}/matches/7/center`);
    expect(Object.keys(early.asked)).not.toContain(`${ORIGIN_API}/me/inbox/unread`);
    early.open("/picks", true);
    expect(
      Object.keys(early.asked).map((x) =>
        x.replace(ORIGIN_API, "").replace(/(kickoff_\w+)=2[^&]+/g, "$1=…"),
      ),
    ).toEqual([
      "/matches?kickoff_after=…&kickoff_before=…&order=asc&limit=200&offset=0",
      "/daily",
      "/transparency",
      "/today/no-pick",
      "/picks?hours=24",
      "/picks/started",
    ]);
    early.open("/somewhere", true);
    expect(Object.keys(early.asked)).toEqual([]);
  });

  test("each answer is read to the end, and arrives as it was", async () => {
    const window: { __early?: Asked } = {};
    run("/home", { window });
    const answer = await window.__early!.asked[`${ORIGIN}/api/v1/today`]!;
    expect(answer!.status).toBe(200);
    expect(await answer!.json()).toEqual({});
  });

  test("no page is asked for twice: the first that fits is the one", () => {
    for (const [address] of FIRST_ASKED)
      expect(address.source.startsWith("^") && address.source.includes("$")).toBe(true);
    expect(run("/matches").filter((x) => x.startsWith("/matches?"))).toHaveLength(1);
  });
});

describe("the product's bars while the app comes (UX-616)", () => {
  const framed = (address: string, how: { reader?: boolean; shadow?: boolean } = {}) => {
    const html = new Map<string, string>();
    run(address, { ...how, html });
    return html.has("data-frame");
  };

  test("for whoever has been in, at every address of the product, whether or not it asks for something ahead", () => {
    for (const address of ["/home", "/matches/7?tab=analysis", "/profile/privacy", "/legal/terms"])
      expect(framed(address)).toBe(true);
    expect(framed("/home", { reader: false })).toBe(false);
  });

  test("never where the page is drawn without them: the list is the gate's own", () => {
    const signedIn: Reader = {
      status: "signed-in",
      consentsDue: false,
      welcomeDue: false,
      limited: false,
      noPrices: false,
      console: true,
    };
    for (const address of NOT_FRAMED) {
      expect(framed(address)).toBe(false);
      expect(frameOf(signedIn, address)).not.toBe("product");
    }
    expect(framed("/admin/overview")).toBe(false);
    expect(framed("/reset-password?token=x")).toBe(false);
    // one that only begins like another is not it
    expect(framed("/welcomes")).toBe(true);
    for (const address of ["/home", "/news", "/players/7", "/polla/i/abc", "/legal/privacy"])
      expect(frameOf(signedIn, address)).toBe("product");
  });

  test("the server draws both and says which with one attribute; the frame is not read out", () => {
    const page = renderToStaticMarkup(createElement(Splash));
    expect(page).toContain('data-testid="first-frame" class="hidden in-data-frame:block"');
    expect(page).toMatch(/aria-hidden="true"[^>]*data-testid="first-frame"/);
    expect(page).toContain("in-data-frame:hidden");
    expect(page).not.toMatch(/<(a|button)\b/);
  });
});

describe("the app takes them", () => {
  /** Every address the app asks for when these questions are asked. */
  async function asks(...questions: Array<() => Promise<unknown>>): Promise<string[]> {
    const seen: string[] = [];
    (globalThis as { window?: unknown }).window = Object.assign(new EventTarget(), {
      location: { origin: ORIGIN },
    });
    globalThis.fetch = ((to: URL) => {
      seen.push(String(to).replace(`${ORIGIN}/api/v1`, ""));
      return Promise.resolve(
        new Response(JSON.stringify({ status: "ok", data: [], reason: null, meta: { total: 0 } })),
      );
    }) as unknown as typeof fetch;
    for (const ask of questions) await ask().catch(() => undefined);
    return seen;
  }

  test("each address of the list is the one its page asks for, letter by letter", async () => {
    setTimeZone(Intl.DateTimeFormat().resolvedOptions().timeZone);
    const { from, to } = dayBounds(todayKey());
    const ask = (q: { queryFn?: unknown }) => () => (q.queryFn as () => Promise<unknown>)();
    const app = await asks(
      v1.me,
      v1.home,
      v1.today,
      v1.todayNews,
      v1.meToday,
      v1.daily,
      v1.inboxUnread,
      v1.activeAnnouncements,
      () => fetchDay(from, to),
      v1.myFavorites,
      v1.liveBoard,
      ask(live.matchView("7")),
      ask(live.center("7")),
      () => v1.matchAvailability("7"),
      () => v1.matchNews("7"),
      ask(live.matchForecast("7", undefined)),
      ask(live.matchReading("7", undefined)),
      () => v1.startedPicks(),
      () => v1.productPicks({ hours: 24 }),
      v1.noPick,
      () => stories.news(),
      () => v1.newsFeed({ mine: false, by: "match", offset: 0, limit: 10 }),
      () => v1.competition("7"),
      () => v1.standings("7"),
      () => v1.competitionReference("7"),
      ask(competitionApi.format("7")),
      v1.competitions,
      () => v1.team("7"),
      ask(clubProfileApi.profile("7")),
      () => v1.player("7"),
      ask(live.playerMatches("7")),
      ask(live.playerMatchesAll("7", ALL_LIMIT)),
      ask(playerNextApi.profile("7")),
      ask(live.oddsFamilies({ day: "today" })),
      ...MAIN_MARKETS.map(
        ({ key, line }) =>
          () =>
            v1.oddsBoard(
              boardParams({ day: "today", market: key, period: "FT", line, limit: DAY_ROWS }),
            ),
      ),
      () => v1.streaks("today"),
      () => v1.transparency(),
      v1.pools,
      ask(live.myOpenPicks),
      ask(live.myOpenParlays),
      () => v1.myPicks({ status: "settled", limit: 25 }),
      () => v1.myParlays({ status: "settled", limit: 20 }),
      ask(live.history("30d", undefined)),
    );
    const ahead = new Set(
      [
        "/home",
        "/matches",
        "/matches/7",
        "/live",
        "/picks",
        "/news",
        "/competitions",
        "/competitions/7",
        "/teams/7",
        "/players/7",
        "/odds",
        "/streaks",
        "/transparency",
        "/polla",
        "/my-picks",
      ].flatMap((page) => run(page)),
    );
    expect([...ahead].filter((x) => !app.includes(x))).toEqual([]);
  });

  test("once: the second time it is asked for as always", async () => {
    const answer = new Response("{}");
    (globalThis as { __early?: Asked }).__early = {
      at: Date.now(),
      asked: { a: Promise.resolve(answer) },
    };
    expect(await takeEarly("a")).toBe(answer);
    expect(await takeEarly("a")).toBeNull();
  });

  test("not one that did not arrive, nor one of a while ago", async () => {
    (globalThis as { __early?: Asked }).__early = {
      at: Date.now(),
      asked: { a: Promise.resolve(null) },
    };
    expect(await takeEarly("a")).toBeNull();
    (globalThis as { __early?: Asked }).__early = {
      at: Date.now() - 60_000,
      asked: { a: Promise.resolve(new Response("{}")) },
    };
    expect(await takeEarly("a")).toBeNull();
  });

  test("a refusal is asked again, but nobody being signed in is an answer", async () => {
    const no = new Response("{}", { status: 403 });
    const nobody = new Response("{}", { status: 401 });
    (globalThis as { __early?: Asked }).__early = {
      at: Date.now(),
      asked: { "/api/v1/home": Promise.resolve(no), "/api/v1/auth/me": Promise.resolve(nobody) },
    };
    expect(await takeEarly("/api/v1/home")).toBeNull();
    expect(await takeEarly("/api/v1/auth/me")).toBe(nobody);
  });

  test("whoever signs in next never gets what was asked for the one before", async () => {
    (globalThis as { __early?: Asked }).__early = {
      at: Date.now(),
      asked: { "/api/v1/me/today": Promise.resolve(new Response("{}")) },
    };
    forgetEarly();
    expect(await takeEarly("/api/v1/me/today")).toBeNull();
    const provider = await Bun.file(new URL("./auth/AuthProvider.tsx", import.meta.url)).text();
    // signing in, signing out and a session that ended
    expect(provider.match(/forgetEarly\(\);/g)).toHaveLength(3);
  });

  test("nothing is asked ahead for an account the product is still closed to", () => {
    expect(opensFor(null)).toBe(false);
    expect(opensFor({})).toBe(true); // an API before the memberships
    expect(opensFor({ consents_due: [], membership: { limited: false } })).toBe(true);
    expect(opensFor({ consents_due: ["terms"] })).toBe(false);
    expect(opensFor({ consents_due: [], membership: { limited: true } })).toBe(false);
  });

  test("it keeps one word of whoever reads here, and no more", () => {
    expect(READER_KEY).toBe("predigol.reader");
    // its list of addresses names two pages of an account; the script itself, nothing of anybody's
    expect(EARLY_SCRIPT.replace(JSON.stringify(NOT_FRAMED), "")).not.toMatch(
      /cookie|email|password/,
    );
  });
});

describe("first of all in the head", () => {
  const page = (...parts: string[]) =>
    new Response(
      new ReadableStream<Uint8Array>({
        start(out) {
          for (const part of parts) out.enqueue(new TextEncoder().encode(part));
          out.close();
        },
      }),
      { headers: { "content-type": "text/html; charset=utf-8", "x-frame-options": "DENY" } },
    );

  test("before the style sheet, with the number of the page's scripts, and nothing else changes", async () => {
    const written = firstInHead(
      page(
        '<!DOCTYPE html><html lang="es"><head><link rel="stylesheet"/>',
        "</head><body>«Añó»</body>",
      ),
      "ask()",
      "n0",
    );
    expect(written.headers.get("x-frame-options")).toBe("DENY");
    expect(await written.text()).toBe(
      '<!DOCTYPE html><html lang="es"><head><script nonce="n0">ask()</script><link rel="stylesheet"/></head><body>«Añó»</body>',
    );
  });

  test("a page that comes in pieces, cut anywhere", async () => {
    const whole =
      '<!DOCTYPE html><html lang="es"><head><title>Añó</title></head><body>€</body></html>';
    const bytes = [...new TextEncoder().encode(whole)];
    const pieces = new Response(
      new ReadableStream<Uint8Array>({
        start(out) {
          for (const byte of bytes) out.enqueue(new Uint8Array([byte]));
          out.close();
        },
      }),
    );
    expect(await firstInHead(pieces, "x", "n").text()).toBe(
      whole.replace("<head>", '<head><script nonce="n">x</script>'),
    );
  });

  test("a page without a head stays as it is", async () => {
    expect(await firstInHead(page("<p>nada</p>"), "x", "n").text()).toBe("<p>nada</p>");
  });
});
