/// <reference types="bun" />
/** The profile says «Baja» only of a player the provider says is out now, and an open old injury never reads as current (UX-343). */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import { Availability, Injuries } from "./PlayerPage";

setLocale("es");

const day = (n: number) => new Date(Date.now() + n * 864e5).toISOString();
const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const player = (over: Partial<Record<"absences" | "sidelined" | "matches", unknown[]>>) =>
  ({
    absences: { status: "ok", reason: null, data: over.absences ?? [] },
    sidelined: { status: "ok", reason: null, data: over.sidelined ?? [] },
    matches: { status: "ok", reason: null, data: over.matches ?? [] },
  }) as unknown as PlayerDetail;

describe("«Baja» under his name", () => {
  test("a player who has played since his open injury has no block at all", () => {
    const d = player({
      sidelined: [{ type: "Illness", start: day(-17).slice(0, 10), end: null }],
      matches: [{ fixture_id: 1, kickoff_at: day(-3), minutes: 84 }],
    });
    expect(renderToStaticMarkup(<Availability d={d} />)).toBe("");
  });

  test("out for the next match: the reason, the match and the source", () => {
    const d = player({
      absences: [{ fixture_id: 2, kickoff_at: day(4), type: "Missing Fixture", reason: "Knock" }],
      matches: [{ fixture_id: 1, kickoff_at: day(-3), minutes: 60 }],
    });
    const html = renderToStaticMarkup(<Availability d={d} />);
    expect(html).toContain('data-state="out"');
    expect(text(html)).toContain("Baja · Golpe para el partido del");
    expect(text(html)).toContain("Según el último parte de bajas.");
    expect(text(html)).not.toContain("desde el");
  });
});

describe("«Lesiones y bajas»", () => {
  test("a period without an end says so, and that it does not mean he is still out", () => {
    const d = player({
      sidelined: [
        { type: "Thigh Injury", start: "2025-08-30", end: null },
        { type: "Knock", start: "2024-10-08", end: "2024-10-16" },
      ],
    });
    const out = text(renderToStaticMarkup(<Injuries d={d} />));
    expect(out).toContain("Lesión de muslo 30 ago 2025 · sin fecha de fin");
    expect(out).toContain("Golpe 8 oct 2024 – 16 oct 2024");
    expect(out).toContain("Sin fecha de fin no quiere decir que siga de baja");
    expect(out).not.toContain("desde el");
  });
});
