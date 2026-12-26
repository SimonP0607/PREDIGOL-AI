/// <reference types="bun" />
/** «Del día | De varios días» (lámina L01): one of PrediGol's two parlays at a time, at every width. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { KindSwitch } from "./KindSwitch";

setLocale("es");

describe("the parlay kind switch", () => {
  test("two choices named in words, the open one marked, at every width", () => {
    const html = renderToStaticMarkup(<KindSwitch active="multiday" onChange={() => undefined} />);
    expect(html).toContain("Del día");
    expect(html).toContain("De varios días");
    expect(html).toContain('aria-label="Qué parlay ver"');
    const of = (kind: string) =>
      html.match(new RegExp(`<button[^>]*data-testid="parlay-kind-${kind}"[^>]*>`))?.[0] ?? "";
    expect(of("multiday")).toContain('aria-checked="true"');
    expect(of("daily")).toContain('aria-checked="false"');
    expect(html).not.toContain("md:hidden");
  });
});
