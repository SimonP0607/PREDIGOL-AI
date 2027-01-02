/// <reference types="bun" />
/**
 * Novedades (plan UX, B6; section 40), without a browser: every entry has an id the server accepts for «seen» (its date
 * and a slug), the newest first, its words in Spanish and English and a link only to a page that exists; «Más» marks it
 * while the newest entry is not the last one the reader saw; an entry says it came from the readers only when it did;
 * and the server's copy the weekly summary by e-mail names them from (B8) is this same list with the same titles.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale, t } from "@/lib/i18n";
import { UpdatesView } from "./UpdatesPage";
import { LATEST_UPDATE, hasUnread } from "./latest";
import { UPDATES, UPDATES_SHOWN, UPDATE_ID, byDay, toldTo, unseenOf, updateDay } from "./updates";
import { t as entryText } from "./updatesText";

afterAll(() => setLocale("es"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/updates"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

describe("the entries", () => {
  test("each id is its day and a slug - the form the server keeps as seen - and none repeats", () => {
    expect(UPDATES.length).toBeGreaterThan(0);
    for (const e of UPDATES) {
      expect([e.id, UPDATE_ID.test(e.id)]).toEqual([e.id, true]);
      expect(e.id.length).toBeLessThanOrEqual(60); // the server's UpdatesSeenIn
      expect(Number.isNaN(Date.parse(updateDay(e.id)))).toBe(false);
    }
    expect(new Set(UPDATES.map((e) => e.id)).size).toBe(UPDATES.length);
    expect(new Set(UPDATES.map((e) => e.key)).size).toBe(UPDATES.length);
  });

  test("the newest first", () => {
    const days = UPDATES.map((e) => e.id.slice(0, 10));
    expect([...days].sort().reverse()).toEqual(days);
    expect(LATEST_UPDATE).toBe(UPDATES[0]!.id);
  });

  test("every entry has its words in Spanish and English, and a link only to a page that exists", () => {
    const pages = [
      /^\/my-picks$/,
      /^\/parlays$/,
      /^\/matches$/,
      /^\/picks$/,
      /^\/profile(#football|#wellbeing|#notifications|\/houses)?$/,
      /^\/help(#telegram)?$/,
      /^\/home$/,
      /^\/help\/how-it-works$/,
      /^\/teams(\?tab=players)?$/,
      /^\/competitions$/,
      /^\/news$/,
      /^\/transparency$/,
      /^\/streaks$/,
      /^\/reto$/,
      /^\/polla$/,
      /^\/donde-verlo$/,
      /^\/que-le-sirve$/,
      /^\/odds$/,
      /^\/inbox$/,
    ];
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const e of UPDATES) {
        for (const part of ["title", "body"])
          expect(entryText(`updates.items.${e.key}.${part}`)).not.toContain("updates.");
        if (e.to || e.go) {
          expect([e.id, pages.some((p) => p.test(e.to ?? ""))]).toEqual([e.id, true]);
          expect(entryText(`updates.go.${e.go}`)).not.toContain("updates.");
        }
      }
      for (const key of [
        "title",
        "intro",
        "fromReaders",
        "suggest.title",
        "suggest.body",
        "suggest.action",
      ])
        expect(t(`support.updates.${key}`)).not.toContain("support.");
    }
  });
});

describe("the server's copy (plan UX, B8: the weekly summary by e-mail names the week's Novedades)", () => {
  test("is this list: the same entries in the same order, with the catalogues' titles in both languages", () => {
    const file = join(
      import.meta.dir,
      "..",
      "..",
      "..",
      "..",
      "backend",
      "src",
      "fbi",
      "customer",
      "updates.json",
    );
    const backend = JSON.parse(readFileSync(file, "utf8")) as {
      entries: { id: string; key: string; kind: string; title: { es: string; en: string } }[];
    };
    expect(backend.entries.map((e) => [e.id, e.key, e.kind])).toEqual(
      UPDATES.map((e) => [e.id, e.key, e.kind]),
    );
    for (const lang of ["es", "en"] as const) {
      setLocale(lang);
      for (const e of backend.entries) {
        expect([e.id, e.title[lang]]).toEqual([e.id, entryText(`updates.items.${e.key}.title`)]);
      }
    }
    setLocale("es");
  });
});

describe("what came after the last visit", () => {
  const list = [{ id: "2026-12-24-c" }, { id: "2026-12-20-b" }, { id: "2026-11-06-a" }];
  test("is marked, and nothing on a first visit or when all of it was seen", () => {
    expect([...unseenOf(list, "2026-11-06-a")]).toEqual(["2026-12-24-c", "2026-12-20-b"]);
    expect([...unseenOf(list, "2026-12-24-c")]).toEqual([]);
    expect([...unseenOf(list, null)]).toEqual([]);
    expect([...unseenOf(list, "2026-01-01-gone")]).toEqual([]);
  });

  test("with the dot and its words for a screen reader", async () => {
    setLocale("es");
    const out = await html(<UpdatesView entries={UPDATES} lastSeen={UPDATES[1]!.id} />);
    expect(out.match(/data-unseen="true"/g)).toHaveLength(1);
    expect(out.match(/data-testid="unread-dot"/g)).toHaveLength(1);
    expect(out).toContain(t("nav.unread"));
    const first = await html(<UpdatesView entries={UPDATES} />);
    expect(first).not.toContain('data-unseen="true"');
  });
});

describe("a reader who chose «Solo fútbol» or a pause (UX-464)", () => {
  const told = toldTo(true, UPDATES);
  const out = UPDATES.filter((e) => !told.includes(e)).map((e) => e.key);
  test("is not told of odds, picks or parlays, nor sent to a page the choice closes", () => {
    expect(toldTo(false, UPDATES)).toBe(UPDATES);
    expect(out).toEqual([
      "sameMatch",
      "dayMatch",
      "forecasts",
      "myPlaces",
      "moreMarkets",
      "picksNotice",
      "noticesTell",
      "percentages",
      "oddsClear",
      "parlaysClear",
      "mineClear",
      "picksClear",
      "homeShort",
      "keepOne",
      "legMatch",
      "marketsToWatch",
      "myBooks",
      "transparency",
      "compactWhy",
      "keyPoints",
      "myPicks",
      "whyPick",
    ]);
    // what the choice itself is, and football: told
    expect(told.map((e) => e.key)).toContain("footballOnly");
    expect(told.map((e) => e.key)).toContain("outlook");
    setLocale("es");
    // a title about them is an entry about them: the next one has to be marked too
    for (const e of told.filter((x) => x.key !== "footballOnly"))
      expect(entryText(`updates.items.${e.key}.title`)).not.toMatch(
        /cuota|pick|parlay|casas|valor|apuesta/i,
      );
  });

  test("and the page counts what it shows; what came since the last visit keeps its mark", async () => {
    setLocale("es");
    const page = await html(
      <UpdatesView entries={UPDATES} noPrices lastSeen="2026-12-20-mis-casas" />,
    );
    expect(page).toContain(`Todo<span class="numeric text-xs opacity-80">${told.length}</span>`);
    expect(page).not.toContain('data-update="2026-12-23-mercados-a-mirar"');
    expect(page.match(/data-unseen="true"/g)!.length).toBe(
      Math.min(
        UPDATES_SHOWN,
        UPDATES.slice(
          0,
          UPDATES.findIndex((e) => e.key === "myBooks"),
        ).filter((e) => told.includes(e)).length,
      ),
    );
  });
});

describe("the owner's notices", () => {
  const notice = (id: number, starts_at: string) => ({ id, starts_at });
  const entry = (id: string) => ({ id, key: "feedback", kind: "new" as const });
  const order = (entries: string[], notices: ReturnType<typeof notice>[]) =>
    byDay(entries.map(entry), notices).map((x) => ("notice" in x ? x.notice.id : x.entry.id));
  test("go where their day puts them, before the rest of that day: an old one does not lead for ever (UX-449)", () => {
    expect(
      order(
        ["2026-12-24-c", "2026-12-20-b", "2026-11-06-a"],
        [notice(7, "2026-11-09T14:00:00Z"), notice(8, "2026-12-20T14:00:00Z")],
      ),
    ).toEqual(["2026-12-24-c", 8, "2026-12-20-b", 7, "2026-11-06-a"]);
    // the entries of a day keep their order
    expect(order(["2026-12-23-b", "2026-12-23-a"], [])).toEqual(["2026-12-23-b", "2026-12-23-a"]);
  });
});

describe("the dot on «Más»", () => {
  test("while the newest entry is not the last one the reader saw", () => {
    expect(hasUnread(null, "2026-11-02-b")).toBe(true);
    expect(hasUnread(undefined, "2026-11-02-b")).toBe(true);
    expect(hasUnread("2026-10-27-a", "2026-11-02-b")).toBe(true);
    expect(hasUnread("2026-11-02-b", "2026-11-02-b")).toBe(false);
    expect(hasUnread(null, null)).toBe(false);
    expect(hasUnread(LATEST_UPDATE)).toBe(false);
  });
});

describe("the page", () => {
  test("the latest entries, newest first, with their day, their words and the way to see them; the rest under a button", async () => {
    setLocale("es");
    const out = await html(<UpdatesView entries={UPDATES} onSuggest={() => {}} />);
    const ids = [...out.matchAll(/data-update="([^"]+)"/g)].map((m) => m[1]);
    expect(UPDATES.length).toBeGreaterThan(UPDATES_SHOWN);
    expect(ids).toEqual(UPDATES.slice(0, UPDATES_SHOWN).map((e) => e.id));
    expect(out).toContain("Ver novedades anteriores");
    expect(out).toContain("Novedades");
    expect(out).toContain(entryText(`updates.items.${UPDATES[0]!.key}.title`));
    expect(out).toContain('data-testid="updates-suggest-open"');
    // a way in with its tab, and one with its anchor, whatever their place in the list
    const ways = UPDATES.filter((e) => /[?#]/.test(e.to ?? "")).slice(0, UPDATES_SHOWN);
    const placed = await html(<UpdatesView entries={ways} />);
    expect(placed).toContain('href="/teams?tab=players"');
    expect(placed).toContain('href="/profile#football"');
  });

  test("with few entries they are all in sight and there is no button", async () => {
    setLocale("es");
    const few = UPDATES.slice(-UPDATES_SHOWN);
    const out = await html(<UpdatesView entries={few} onSuggest={() => {}} />);
    const ids = [...out.matchAll(/data-update="([^"]+)"/g)].map((m) => m[1]);
    expect(ids).toEqual(few.map((e) => e.id));
    expect(out).not.toContain('data-testid="updates-older"');
    expect(out).toContain("27 oct 2026");
    expect(out).toContain(entryText("updates.items.myPicks.title"));
    expect(out).toContain('href="/my-picks"');
  });

  test("with messages to PrediGol off, the way to the help instead", async () => {
    setLocale("en");
    const out = await html(<UpdatesView entries={UPDATES} />);
    expect(out).toContain("What&#x27;s new");
    expect(out).not.toContain('data-testid="updates-suggest-open"');
    expect(out).toContain('href="/help"');
  });

  test("an entry says it came from the readers' comments only when it did", async () => {
    setLocale("es");
    const plain = await html(
      <UpdatesView entries={[{ id: "2026-11-02-x", key: "feedback", kind: "new" }]} />,
    );
    expect(plain).not.toContain('data-testid="update-from-readers"');
    const theirs = await html(
      <UpdatesView
        entries={[{ id: "2026-11-02-x", key: "feedback", kind: "new", fromReaders: true }]}
      />,
    );
    expect(theirs).toContain('data-testid="update-from-readers"');
    expect(theirs).toContain(t("support.updates.fromReaders"));
  });
});

describe("the kinds and the filters (decision 9)", () => {
  test("every entry has a kind, and the filters count what they show", async () => {
    const { UPDATE_KINDS, countByFilter, matchesFilter } = await import("./updates");
    for (const e of UPDATES) expect(UPDATE_KINDS as readonly string[], e.id).toContain(e.kind);
    const counts = countByFilter(UPDATES);
    expect(counts.all).toBe(UPDATES.length);
    expect(counts.new + counts.improvement + counts.fix).toBe(
      UPDATES.filter((e) => e.kind !== "notice").length,
    );
    for (const f of ["new", "improvement", "fix"] as const)
      expect(UPDATES.filter((e) => matchesFilter(e.kind, f)).length, f).toBe(counts[f]);
    expect(matchesFilter("notice", "all")).toBe(true);
    expect(matchesFilter("notice", "new")).toBe(false);
  });
});
