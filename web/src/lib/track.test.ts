/// <reference types="bun" />
/**
 * Plan UX, A6: the browser's catalog of product events is the backend's, event by event and property by property, and
 * nothing outside it is ever sent. That the events of a journey arrive is checked in the browser
 * (e2e/analytics.spec.ts).
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  EVENTS,
  deviceOf,
  noteLocation,
  noteNoticeLanding,
  originOf,
  screenOf,
  validEvent,
  withinBurst,
} from "./track";
import { GUIDE_KEYS } from "./api/v1/types_guides";

const BACKEND = join(
  import.meta.dir,
  "..",
  "..",
  "..",
  "backend",
  "src",
  "fbi",
  "customer",
  "events_catalog.json",
);

describe("the catalog of product events", () => {
  test("is the backend's: the same 41 events, groups, sources and properties", () => {
    const backend = JSON.parse(readFileSync(BACKEND, "utf8")) as {
      events: Record<string, { group: string; source: string; props: Record<string, unknown> }>;
    };
    expect(Object.keys(EVENTS).sort()).toEqual(Object.keys(backend.events).sort());
    expect(Object.keys(EVENTS)).toHaveLength(41);
    for (const [name, spec] of Object.entries(backend.events)) {
      const mine = (EVENTS as Record<string, { group: string; source: string; props: unknown }>)[
        name
      ];
      expect(mine?.group, name).toBe(spec.group);
      expect(mine?.source, name).toBe(spec.source);
      expect(JSON.parse(JSON.stringify(mine?.props)), name).toEqual(spec.props);
    }
  });

  test("the guide events carry exactly the closed list of guides (UX-032)", () => {
    for (const name of [
      "guide_started",
      "guide_completed",
      "guide_skipped",
      "guide_paused",
    ] as const) {
      expect([...EVENTS[name].props.guide.enum], name).toEqual([...GUIDE_KEYS]);
    }
    const guides = readFileSync(
      join(import.meta.dir, "..", "..", "..", "backend", "src", "fbi", "customer", "guides.py"),
      "utf8",
    );
    const declared = /GuideKey = Literal\[([^\]]+)\]/.exec(guides)?.[1] ?? "";
    expect(declared.match(/"([a-z_]+)"/g)?.map((g) => g.replaceAll('"', ""))).toEqual([
      ...GUIDE_KEYS,
    ]);
    expect(
      validEvent("guide_skipped", { guide: "profile", version: 1, step: 2, method: "escape" }),
    ).toEqual({
      guide: "profile",
      version: 1,
      step: 2,
      method: "escape",
    });
    expect(validEvent("guide_started", { guide: "nothing", version: 1 })).toBeNull();
    expect(validEvent("guide_started", { guide: "picks", version: 100 })).toBeNull();
    expect(validEvent("guide_paused", { guide: "picks", version: 1, step: 10 })).toBeNull();
  });

  test("sends only what the catalog allows, and never a server's event", () => {
    expect(validEvent("match_opened", { origin: "home", match_id: 1234 })).toEqual({
      origin: "home",
      match_id: 1234,
    });
    expect(validEvent("match_opened", { origin: "somewhere" })).toBeNull();
    expect(validEvent("match_opened", { match_id: -1 })).toBeNull();
    expect(validEvent("match_opened", { query: "free text" })).toBeNull();
    expect(validEvent("search_submitted", { results: 3.5 })).toBeNull();
    expect(validEvent("term_explained", { term: "cuota según PrediGol" })).toBeNull();
    expect(validEvent("term_explained", { term: "fair_odds" })).toEqual({ term: "fair_odds" });
    expect(validEvent("analysis_helpful_voted", { helpful: "yes" })).toBeNull();
    expect(validEvent("account_activated", {})).toBeNull();
    expect(validEvent("no_such_event", {})).toBeNull();
    expect(validEvent("pick_removed", { origin: undefined })).toEqual({});
  });

  test("a word the help could not answer is 3 to 20 lower-case letters: never a number, an address or a phrase (AP-H02)", () => {
    expect(validEvent("help_unanswered", { term: "reembolso" })).toEqual({ term: "reembolso" });
    for (const term of [
      "ab",
      "a".repeat(21),
      "Reembolso",
      "mi clave",
      "juan.perez",
      "123",
      "a@b",
      "año",
    ]) {
      expect(validEvent("help_unanswered", { term }), term).toBeNull();
    }
    expect(validEvent("help_unanswered", { text: "reembolso" })).toBeNull();
  });

  test("a pick's or a leg's market is one of the five, and a screen is a group of a closed list", () => {
    expect(validEvent("pick_saved", { origin: "market", market: "BTTS" })).toEqual({
      origin: "market",
      market: "BTTS",
    });
    expect(validEvent("slip_leg_added", { legs: 2, market: "OU" })).toEqual({
      legs: 2,
      market: "OU",
    });
    expect(validEvent("slip_leg_added", { legs: 2, market: undefined })).toEqual({ legs: 2 });
    expect(validEvent("pick_saved", { market: "CS" })).toBeNull();
    expect(validEvent("slip_leg_added", { market: "OU_2.5" })).toBeNull();
    expect(validEvent("screen_viewed", { screen: "my_picks" })).toEqual({ screen: "my_picks" });
    expect(validEvent("screen_viewed", { screen: "/matches/123?q=real" })).toBeNull();
    expect(validEvent("screen_viewed", { path: "/home" })).toBeNull();
    expect(validEvent("screen_viewed", { screen: "match", match_id: 5 })).toBeNull();
  });

  test("the screen a path is: its kind, never the address, a search or an id", () => {
    expect(screenOf("/")).toBe("home");
    expect(screenOf("/home")).toBe("home");
    expect(screenOf("/matches")).toBe("matches");
    expect(screenOf("/matches/")).toBe("matches");
    expect(screenOf("/matches/18423")).toBe("match");
    expect(screenOf("/matches/18423?tab=markets")).toBe("match");
    expect(screenOf("/my-picks")).toBe("my_picks");
    expect(screenOf("/help/glossary")).toBe("help");
    expect(screenOf("/help/messages/77")).toBe("help");
    expect(screenOf("/legal/privacy")).toBe("legal");
    for (const path of ["/live", "/picks", "/parlays", "/odds", "/updates", "/transparency"]) {
      expect(screenOf(path)).toBe(path.slice(1) as ReturnType<typeof screenOf>);
    }
    expect(screenOf("/profile")).toBe("profile");
    expect(screenOf("/welcome")).toBe("welcome");
    expect(screenOf("/admin/analytics")).toBe("other");
    expect(screenOf("/something-new")).toBe("other");
    // whatever it is given, what comes out is one of the catalog's values
    const allowed = (EVENTS.screen_viewed.props.screen as unknown as { enum: readonly string[] })
      .enum;
    for (const path of ["/", "/x/y/z", "/matches/9", "/my-picks", "", "/%20"]) {
      expect(allowed).toContain(screenOf(path));
    }
  });

  test("the origin and the device class", () => {
    expect(originOf(null)).toBe("direct");
    expect(originOf("/home")).toBe("home");
    expect(originOf("/my-picks")).toBe("my_picks");
    expect(originOf("/matches/12")).toBe("other");
    // Plan UX, B7: the page a tapped notice opened says so; the next page says where the reader came from
    noteLocation("/matches/12");
    noteNoticeLanding();
    expect(originOf()).toBe("notification");
    noteLocation("/my-picks");
    expect(originOf()).toBe("other");
    expect([deviceOf(320), deviceOf(767), deviceOf(768), deviceOf(1024), deviceOf(1025)]).toEqual([
      "phone",
      "phone",
      "tablet",
      "tablet",
      "desktop",
    ]);
  });

  test("a page that goes round and round is not heard more than a hundred times in ten seconds (UX-604)", () => {
    const at = 1_000_000;
    const went = Array.from({ length: 140 }, (_, i) => withinBurst(at + i));
    expect(went.filter(Boolean)).toHaveLength(100);
    expect(withinBurst(at + 9_999)).toBe(false);
    expect(withinBurst(at + 10_000)).toBe(true); // and what comes after is heard again
  });
});
