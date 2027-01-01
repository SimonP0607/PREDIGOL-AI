/// <reference types="bun" />
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale, t } from "@/lib/i18n";
import { StepCard } from "./FirstSteps";

afterEach(() => setLocale("es"));
const nothing = () => undefined;
const card = (at: number, total: number) =>
  renderToStaticMarkup(
    <StepCard
      step="team"
      at={at}
      total={total}
      title={t("home.first.team.title")}
      body={t("home.first.team.body")}
      action={<button type="button">{t("home.first.team.action")}</button>}
      onLater={nothing}
      onHide={nothing}
    />,
  );

describe("the card of the first steps (UX-640)", () => {
  test("one step with its place, its button, «Ahora no» and the way to put them all away", () => {
    const html = card(1, 4);
    expect(html).toContain("Primeros pasos");
    expect(html).toContain("1 de 4");
    expect(html).toContain("¿De qué equipo eres?");
    expect(html).toContain("Buscar mi equipo");
    expect(html).toContain("Ahora no");
    expect(html).toContain('aria-label="Ocultar los primeros pasos"');
  });

  test("the bar has one piece for each step: the ones behind, this one and the ones to come", () => {
    const html = card(2, 3);
    expect(html.match(/h-1 flex-1/g)).toHaveLength(3);
    expect(html.match(/bg-primary"/g)).toHaveLength(1);
    expect(html.match(/bg-gold"/g)).toHaveLength(1);
    expect(html.match(/bg-border"/g)).toHaveLength(1);
  });

  test("in English", () => {
    setLocale("en");
    const html = card(1, 4);
    for (const said of ["First steps", "1 of 4", "Who do you support?", "Find my team", "Not now"])
      expect(html).toContain(said);
  });
});
