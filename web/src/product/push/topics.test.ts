/// <reference types="bun" />
/** What a reader hears of a team, said the same everywhere (UX-594): the rows of the profile, the sentence of a team and the words of a moment. */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import en from "@/locales/en/push.json";
import es from "@/locales/es/push.json";
import type { PushCategory } from "@/lib/api/v1/types_push";
import { setLocale } from "@/lib/i18n";
import { setDisplay } from "@/lib/display";
import { setTimeZone } from "@/lib/time";
import { IMPORTANT, pushState } from "./pushFixtures";
import {
  flipped,
  followedSide,
  OUR_ROWS,
  rowOn,
  SAVED_ROWS,
  TEAM_ROWS,
  TOPICS,
  topicsText,
} from "./topics";
import { capital, dayAndHour, placeOf } from "./words";

const ROWS = [...TEAM_ROWS, ...SAVED_ROWS, ...OUR_ROWS];
const row = (key: string) => ROWS.find((r) => r.key === key)!;

describe("the rows of the profile", () => {
  test("every category the server knows is in one of them, and once", () => {
    const all = ROWS.flatMap((r) => r.categories).sort();
    expect(all).toEqual((Object.keys(IMPORTANT) as PushCategory[]).sort());
  });

  test("«Mientras juegan» is the goals and the red cards together: on while both are, and a tap changes both", () => {
    const during = row("during");
    expect(rowOn(during, IMPORTANT)).toBe(true);
    expect(rowOn(during, { ...IMPORTANT, reds: false })).toBe(false);
    expect(flipped(during, IMPORTANT)).toEqual({ goals: false, reds: false });
    expect(flipped(during, { ...IMPORTANT, reds: false })).toEqual({ goals: true, reds: true });
  });

  test("beyond «Lo importante» there is only what it does not turn on", () => {
    for (const r of ROWS.filter((x) => x.extra)) expect(rowOn(r, IMPORTANT)).toBe(false);
  });

  test("each has its words in both languages", () => {
    for (const texts of [es, en])
      for (const r of ROWS) {
        const said = texts.profile.row[r.key as keyof typeof texts.profile.row];
        expect([r.key, Boolean(said.title && said.help)]).toEqual([r.key, true]);
      }
  });
});

describe("what a sentence says of a team", () => {
  beforeEach(() => setLocale("es"));

  test("in the order of a match, and the red cards go without saying beside the goals", () => {
    expect(topicsText(["end", "goals", "reds", "lineup"])).toBe(
      "las alineaciones, los goles y el resultado",
    );
    expect(topicsText(["reds"])).toBe("las rojas");
    expect(topicsText(TOPICS)).toBe(
      "las alineaciones, cuándo empieza, los goles, el descanso, el resultado y la crónica",
    );
  });

  test("the side of a match they hear of: the home one first, or the one that tells more", () => {
    const state = pushState();
    const [first, second, silent, other] = [1, 2, 3, 9].map((id) => ({ id, name: `E${id}` }));
    expect(followedSide(state, [first!, other!])?.name).toBe("E1");
    expect(followedSide(state, [second!, first!])?.name).toBe("E1");
    expect(followedSide(state, [silent!, second!])).toEqual({
      name: "E2",
      topics: ["goals", "end"],
    });
    // followed with nothing to be told is as if they did not follow it: the bell offers everything
    expect(followedSide(state, [silent!, other!])).toBeNull();
    expect(followedSide(undefined, [first!, second!])).toBeNull();
  });
});

describe("a moment in words", () => {
  const now = Date.parse("2026-12-30T15:00:00-05:00");
  beforeEach(() => {
    setLocale("es");
    setTimeZone("America/Bogota");
  });
  afterEach(() => {
    setTimeZone("UTC");
    setDisplay(null);
  });

  test("«hoy a las», «ayer a la una», and the day when it is far", () => {
    setDisplay({ time_format: "12h" });
    const said = (at: string) => dayAndHour(at, now).replace(/[\s\u00a0\u202f]+/g, " ");
    expect(said("2026-12-30T09:02:00-05:00")).toBe("hoy a las 9:02 am");
    expect(said("2026-12-29T13:15:00-05:00")).toBe("ayer a la 1:15 pm");
    expect(said("2026-12-31T20:20:00-05:00")).toBe("mañana a las 8:20 pm");
    expect(said("2027-01-16T20:20:00-05:00")).toMatch(/^el .*16 ene.* a las 8:20 pm$/);
    expect(capital("ayer a la 1:15 pm")).toBe("Ayer a la 1:15 pm");
  });

  test("this phone, this computer, this device: a tablet is not called a phone", () => {
    expect(placeOf("ios", "Mozilla/5.0 (iPhone; CPU iPhone OS 26_2 like Mac OS X)")).toBe("phone");
    expect(placeOf("ios", "Mozilla/5.0 (iPad; CPU OS 26_2 like Mac OS X)")).toBe("other");
    expect(placeOf("android", "Mozilla/5.0 (Linux; Android 16) Chrome/143.0 Mobile Safari")).toBe(
      "phone",
    );
    expect(placeOf("android", "Mozilla/5.0 (Linux; Android 16) Chrome/143.0 Safari")).toBe("other");
    expect([
      placeOf("windows", ""),
      placeOf("macos", ""),
      placeOf("linux", ""),
      placeOf("other", ""),
    ]).toEqual(["computer", "computer", "computer", "other"]);
  });
});
