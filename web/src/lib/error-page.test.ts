/// <reference types="bun" />
/** The server's own error page speaks the reader's language (plan UX, A1, defect F08: it was English only). */
import { describe, expect, test } from "bun:test";
import { renderErrorPage } from "./error-page";

describe("the server's error page", () => {
  test("in Spanish by default, with lang=es", () => {
    const html = renderErrorPage();
    expect(html).toContain('<html lang="es">');
    expect(html).toContain("No pudimos cargar esta página");
    expect(html).toContain("Reintentar");
    expect(html).not.toContain("could not load");
  });

  test("in English when the reader reads English", () => {
    const html = renderErrorPage("en");
    expect(html).toContain('<html lang="en">');
    expect(html).toContain("We could not load this page");
    expect(html).not.toContain("Reintentar");
  });

  test("runs no script: the policy that may go with it lets none run (SEG-022)", () => {
    for (const locale of ["es", "en"] as const) {
      const html = renderErrorPage(locale);
      expect(html).not.toMatch(/<script|\son[a-z]+=|javascript:/i);
      expect(html).toContain('<a class="primary" href="">'); // the same address again
    }
  });
});
