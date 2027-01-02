/// <reference types="bun" />
/**
 * The bell of a match (UX-594), without a browser: how long before, its goals and its end, its start and half-time, or nothing of it. What they
 * get already for following one of its teams is shown on and cannot be chosen twice; once it is being played, nothing is left to be told
 * before it starts; and the bell is lit only for what they asked for here.
 */
import { beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { MatchAlert, MatchAlertIn } from "@/lib/api/v1/types_push";
import { setLocale } from "@/lib/i18n";
import { bellOn, MatchBellForm } from "./MatchBell";
import type { Followed } from "./topics";

beforeEach(() => setLocale("es"));

const NOTHING: MatchAlertIn = { minutes_before: null, goals: false, more: false, muted: false };
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const draw = (
  value: Partial<MatchAlertIn> = {},
  { followed = null, playing = false }: { followed?: Followed | null; playing?: boolean } = {},
) =>
  renderToStaticMarkup(
    <MatchBellForm
      value={{ ...NOTHING, ...value }}
      playing={playing}
      followed={followed}
      busy={false}
      onChange={() => {}}
      onMute={() => {}}
    />,
  );
/** Whether a switch is on, and whether it can be changed. */
const row = (html: string, id: string) => {
  const tag = new RegExp(`<button[^>]*data-testid="${id}"[^>]*>`).exec(html)?.[0];
  return tag && [tag.includes('aria-checked="true"'), !tag.includes('disabled=""')];
};

describe("the sheet of a match", () => {
  test("how long before, one of four; each goal and the end; the start and the half-time; and the way to silence it", () => {
    const html = draw({ minutes_before: 30, goals: true });
    expect(words(html)).toBe(
      "Recordarme antes No 15 min 30 min 1 hora Cada gol y el final En cuanto pasa, hasta que termine el partido. Activado " +
        "También empieza y descanso Desactivado Silenciar este partido Si no quieres saber cómo va, por ejemplo porque lo verás más tarde.",
    );
    expect(html).toMatch(/value="30"[^>]*checked=""|checked=""[^>]*value="30"/);
    expect(row(html, "match-bell-goals")).toEqual([true, true]);
    expect(row(html, "match-bell-more")).toEqual([false, true]);
  });

  test("what following a team gives already is on, says why and is not chosen twice", () => {
    const junior: Followed = { name: "Junior", topics: ["lineup", "goals", "reds", "end"] };
    const html = draw({}, { followed: junior });
    expect(row(html, "match-bell-goals")).toEqual([true, false]);
    expect(words(html)).toContain("Cada gol y el final Ya lo tienes, por seguir a Junior.");
    expect(row(html, "match-bell-more")).toEqual([false, true]);
    // only one of the two things of a row: it is still theirs to ask for
    expect(
      row(draw({}, { followed: { name: "Junior", topics: ["goals"] } }), "match-bell-goals"),
    ).toEqual([false, true]);
  });

  test("being played: no reminder nor start, only what is still to happen", () => {
    const html = draw({ goals: true }, { playing: true });
    expect(html).not.toContain('type="radio"');
    expect(row(html, "match-bell-goals")).toEqual([true, true]);
    expect(row(html, "match-bell-more")).toBeUndefined();
    expect(html).toContain('data-testid="match-bell-mute"');
  });
});

test("the bell is lit for what they asked for here, never for a match they silenced", () => {
  const alert = (patch: Partial<MatchAlert>): MatchAlert => ({
    fixture_id: 7,
    on: true,
    kickoff_at: null,
    ...NOTHING,
    ...patch,
  });
  expect(bellOn(undefined, false)).toBe(false);
  expect(bellOn(alert({ on: false }), false)).toBe(false);
  expect(bellOn(alert({ minutes_before: 30 }), false)).toBe(true);
  expect(bellOn(alert({ minutes_before: 30 }), true)).toBe(false); // it was before it started
  expect(bellOn(alert({ goals: true }), true)).toBe(true);
  expect(bellOn(alert({ more: true }), false)).toBe(true);
  expect(bellOn(alert({ muted: true }), false)).toBe(false);
});
