/// <reference types="bun" />
/**
 * What a chat shows under the link of a match (PM-14-09, FE-013): the head for whoever asks without a session, nothing new for a reader, and the
 * button «Compartir» behind its switch.
 */
import { describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import { setLocale, t } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { ShareMatch } from "@/product/match/ShareMatch";
import { matchHead, needsPreview, shareOf, type MatchShare } from "./matchShare";
import { inSheet } from "./sheet";

setLocale("es");

const share: MatchShare = {
  title: "Newcastle vs Manchester City",
  description:
    "Premier League inglesa · Sábado 26 de diciembre · Jornada 18 · 3:00 p. m. en Colombia",
  image: "/api/v1/share/matches/7.png?v=0a1b2c3d",
};
const matches = [{ loaderData: { locale: "es" } }];
const head = (loaderData: MatchShare | null) =>
  matchHead({ matches, params: { fixtureId: "7" }, loaderData }).meta as Record<string, string>[];

describe("FE-013 · the preview of a shared match", () => {
  test("only a visitor without a session needs it, and only of a match", () => {
    expect(needsPreview("7892", null)).toBe(true);
    expect(needsPreview("7892", "theme=dark")).toBe(true);
    expect(needsPreview("7892", "a=1; __Host-predigol_session=abc")).toBe(false);
    expect(needsPreview("7892", "predigol_session=abc")).toBe(false);
    for (const id of ["abc", "0", "-3", "7/../../me", "12345678901", ""])
      expect(needsPreview(id, null)).toBe(false);
  });

  test("the head says the match, its picture whole and nothing of a price", () => {
    const said = Object.fromEntries(
      head(share).map((m) => [m["property"] ?? m["name"], m["content"]]),
    );
    expect(said["og:title"]).toBe(share.title);
    expect(said["og:description"]).toBe(share.description);
    expect(said["og:image"]?.endsWith(share.image)).toBe(true);
    expect([said["og:image:width"], said["og:image:height"], said["og:image:type"]]).toEqual([
      "1200",
      "630",
      "image/png",
    ]);
    expect(said["og:url"]?.endsWith("/matches/7")).toBe(true);
    expect(said["twitter:card"]).toBe("summary_large_image");
  });

  test("with nothing to say, the head is the one it was", () => {
    expect(head(null)).toEqual([{ title: "Partidos · PrediGol" }]);
  });

  test("an answer that is not one says nothing: no half preview, no picture from elsewhere", () => {
    expect(shareOf(share)).toEqual(share);
    for (const body of [
      null,
      "x",
      {},
      { ...share, title: 3 },
      { ...share, image: "https://otra.example/x.png" },
    ])
      expect(shareOf(body)).toBeNull();
  });
});

describe("FE-013 · «Compartir»", () => {
  const me = (extra: Record<string, unknown>) => (client: QueryClient) =>
    client.setQueryData(["auth", "me"], { id: 1, role: "USER", ...extra });

  test("while the switch is off there is no button", async () => {
    expect(await renderPage(<ShareMatch id={7} name="A – B" />, me({}))).not.toContain(
      "match-share",
    );
  });

  test("on, one button that says what it shares", async () => {
    const html = await renderPage(<ShareMatch id={7} name="A – B" />, me({ share_card: true }));
    expect(html).toContain('data-testid="match-share"');
    expect(html).toContain('aria-label="Compartir este partido"');
  });

  test("a sheet the reader closes was opened; one that fails leaves the link to be copied", async () => {
    const had = Object.getOwnPropertyDescriptor(navigator, "share");
    const answers = async (error: string | null) => {
      const value = async () => {
        if (error) throw new DOMException("", error);
      };
      Object.defineProperty(navigator, "share", { value, configurable: true });
      return inSheet({ title: "A – B", url: "https://predigolai.com/matches/7" });
    };
    try {
      expect(await answers(null)).toBe(true);
      expect(await answers("AbortError")).toBe(true);
      expect(await answers("NotAllowedError")).toBe(false);
    } finally {
      if (had) Object.defineProperty(navigator, "share", had);
      else delete (navigator as { share?: unknown }).share;
    }
    expect(t("match.share.failed", { link: "predigolai.com/matches/7" })).toBe(
      "No se pudo copiar. El enlace del partido es predigolai.com/matches/7",
    );
  });
});
