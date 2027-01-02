/** What the owner is told of where a question came from (plan UX, A14), without a browser: also what its reader had tried with the bot (UX-605). */
import { afterEach, describe, expect, test } from "bun:test";
import type { AdminTicket, SupportContext } from "@/lib/api/v1/types_support";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { ContextBlock } from "./SupportPage";

const words = (html: string) =>
  html
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const told = async (context: SupportContext | null) =>
  words(await renderPage(<ContextBlock ticket={{ id: 14, context } as unknown as AdminTicket} />));

afterEach(() => setLocale("es"));

describe("a question's context", () => {
  test("what was tried with the bot is said in words, so that nobody begins again", async () => {
    expect(await told({ device: "phone", tried: ["notice_sent", "notice_checked"] })).toBe(
      "Desde dónde escribió Dispositivo Teléfono Ya probó con el bot La prueba salió bien y no le llegó. Revisó «No molestar», los permisos y la batería",
    );
    expect(await told({ tried: ["page"] })).toContain("Cerró y abrió la página, y cambió de red");
    setLocale("en");
    expect(await told({ tried: ["notice_off"] })).toContain("Already tried with the bot");
  });

  test("of a mistake, its match; and without any, that there is none", async () => {
    expect(await told({ match_id: 812 })).toBe("Desde dónde escribió Partido #812");
    expect(await told({ tried: [] })).not.toContain("Ya probó");
    expect(await told(null)).toBe("Sin más datos");
  });
});
