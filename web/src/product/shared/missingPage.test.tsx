/** A club, a player or a competition that is not there: what happened as the page's title, and the way to the list (UX-441). */
import { describe, expect, test } from "bun:test";
import { renderPage } from "@/product/match/phaseFixtures";
import { EmptyState } from "./States";
import { MissingPage } from "./MissingPage";

describe("a page whose club, player or competition is not there", () => {
  test("says it in its title and gives the way to the list", async () => {
    const html = await renderPage(
      <MissingPage title="Este equipo no existe o no tiene datos." to="/teams" list="Equipos" />,
      () => undefined,
    );
    expect(html).toMatch(/<h1[^>]*>Este equipo no existe o no tiene datos\.<\/h1>/);
    expect(html).toContain('href="/teams"');
    expect(html).toContain("Equipos");
  });

  test("an empty block inside a page keeps its sentence out of the headings", async () => {
    const html = await renderPage(<EmptyState title="Sin datos" />, () => undefined);
    expect(html).not.toContain("<h1");
    expect(html).toContain("Sin datos");
  });
});
