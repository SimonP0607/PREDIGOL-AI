/// <reference types="bun" />
/**
 * What a chat shows under the link of a «polla» (UX-632): the invitation's own words, one picture that a chat takes, and nothing that the link
 * alone would give away.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import es from "@/locales/es/pools.json";
import { anyPage, PICTURE, signedOut, type Preview } from "./preview";
import { invitation, poolHead } from "./poolShare";

const matches = [{ loaderData: { locale: "es" } }];
const head = (loaderData: Preview | null) =>
  poolHead({ matches, params: { code: "abcdefghjkmn" }, loaderData }).meta as Record<
    string,
    string
  >[];

/** The size a JPEG says it has: its first frame header. */
function sizeOf(file: Buffer): { width: number; height: number } {
  for (let at = 2; at < file.length;) {
    const mark = file.readUInt16BE(at);
    if (mark === 0xffc0 || mark === 0xffc2)
      return { height: file.readUInt16BE(at + 5), width: file.readUInt16BE(at + 7) };
    at += 2 + file.readUInt16BE(at + 2);
  }
  throw new Error("no frame header");
}

describe("UX-632 · the preview of an invitation", () => {
  test("it says the words of the page it opens, and the picture whole", async () => {
    const said = Object.fromEntries(
      head(await invitation()).map((m) => [
        m["property"] ?? m["name"] ?? "title",
        m["content"] ?? m["title"],
      ]),
    );
    expect(said["title"]).toBe("La polla · PrediGol");
    expect(said["og:title"]).toBe(es.invited.title);
    expect(said["og:description"]).toBe(
      "Pon tus marcadores y mídete con tus amigos. Sin plata y sin premios: solo puntos. Mayores de 18 años.",
    );
    expect(said["og:url"]?.endsWith("/polla/i/abcdefghjkmn")).toBe(true);
    expect(said["og:image"]?.endsWith("/share-1/polla.jpg")).toBe(true);
    expect(said["og:image:type"]).toBe("image/jpeg");
    expect(said["twitter:card"]).toBe("summary_large_image");
  });

  test("the picture is there, of the size it says and light enough for a chat to draw it", async () => {
    const { image } = await invitation();
    const file = readFileSync(join(import.meta.dir, "../../../public", image));
    expect(sizeOf(file)).toEqual({ width: 1200, height: 630 });
    expect(file.length).toBeLessThan(300_000);
  });

  test("any other page brings PrediGol's own picture, and one with its own puts it in the same place", async () => {
    const general = anyPage().map((m) => ("property" in m ? m.property : m.name));
    const own = head(await invitation()).map((m) => m["property"] ?? m["name"]);
    for (const tag of general) expect(own).toContain(tag);
    const file = readFileSync(join(import.meta.dir, "../../../public", PICTURE));
    expect(sizeOf(file)).toEqual({ width: 1200, height: 630 });
    expect(file.length).toBeLessThan(300_000);
  });

  test("a reader with a session, and the browser, get the page's title and no more", () => {
    expect(head(null)).toEqual([{ title: "La polla · PrediGol" }]);
    expect(signedOut("a=1; __Host-predigol_session=abc")).toBe(false);
    expect(signedOut(null)).toBe(true);
  });
});
