/// <reference types="bun" />
/** Somebody who writes in the help's search that they may hurt themselves is told where to call, and never «nada coincide» (UX-596). */
import { describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { SupportState } from "@/lib/api/v1/types_support";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { ASKED } from "./asked.fixture";
import { intentOf } from "./assistantFlows";
import { inCrisis } from "./harm";
import { HelpPage } from "./HelpPage";

setLocale("es");

const support = (client: QueryClient) =>
  client.setQueryData(live.support.queryKey, {
    enabled: true,
    contact: {
      whatsapp: null,
      email: null,
      hours: null,
      channels: [],
      telegram_url: null,
      telegram_bot: null,
    },
    assistant: true,
    categories: [],
    tickets: [],
    max_text: 2000,
    max_open: 3,
  } satisfies SupportState);
const page = (typed: string) => renderPage(<HelpPage typed={typed} />, support);

describe("the search of the help", () => {
  test("says where to call to whoever may hurt themselves, and nothing it did not find", async () => {
    for (const typed of ["me quiero morir", "no puedo más", "mi hijo se quiere matar"]) {
      const html = await page(typed);
      expect(html).toContain('data-testid="help-crisis"');
      expect(html).toContain('href="tel:106"');
      expect(html).toContain('href="tel:123"');
      expect(html).not.toContain("Nada coincide");
      expect(html).not.toContain('data-testid="help-faq"');
      // a person still answers
      expect(html).toContain('data-testid="help-contact"');
    }
  });

  test("answers any other doubt as before", async () => {
    const found = await page("renovar");
    expect(found).not.toContain("help-crisis");
    expect(found).toContain('data-testid="help-faq"');
    expect(await page("xyzxyz")).toContain("Nada coincide con «xyzxyz»");
    expect(await page("")).not.toContain("help-crisis");
  });

  test("tells it as the assistant does, phrase by phrase", () => {
    for (const [text, to] of [...ASKED.es, ...ASKED.en]) {
      const said = intentOf(text)?.next;
      expect([text, inCrisis(text)]).toEqual([text, Boolean(said && "crisis" in said)]);
      if (to === "crisis") expect(inCrisis(text)).toBe(true);
    }
  });
});
