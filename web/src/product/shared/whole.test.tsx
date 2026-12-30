/** UX-421: the figures of a running text are never cut by the end of a line. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { whole } from "./whole";

const html = (text: string) => renderToStaticMarkup(<p>{whole(text)}</p>);
const kept = (text: string) =>
  [...html(text).matchAll(/<span class="whitespace-nowrap">([^<]+)<\/span>/g)].map((m) => m[1]);

describe("the figures of a running text", () => {
  test("a score, a formation, a season and a percentage are one piece each", () => {
    expect(
      kept("Ganó 2–1 con un 3-5-2 y el 61 % de posesión en la 2026-27; antes, un 52,3\u00a0%."),
    ).toEqual(["2–1", "3-5-2", "61 %", "2026-27", "52,3\u00a0%"]);
  });

  test("so is a figure out of a hundred, in both languages (UX-443)", () => {
    expect(kept("Ha perdido 10 de sus 15 partidos (35 de cada 100).")).toEqual(["35 de cada 100"]);
    expect(kept("It has lost 10 of its 15 matches (35 in 100).")).toEqual(["35 in 100"]);
  });

  test("so is a player's initial with his surname (UX-448)", () => {
    expect(kept("No cuenta con O. McBurnie, V. van Dijk ni con N. N’Golo-Kanté.")).toEqual([
      "O. McBurnie",
      "V. van",
      "N. N’Golo-Kanté",
    ]);
    expect(kept("Vuelve J. J. Okocha, con 3 goles.")).toEqual(["J. J. Okocha"]);
  });

  test("so is an hour with its half of the day (UX-581)", () => {
    expect(kept("Publicado a las 10:12 a. m., con cuotas de las 9:05 a.\u00a0m.")).toEqual([
      "10:12 a. m.",
      "9:05 a.\u00a0m.",
    ]);
    expect(kept("Se juega a las 19:30 y a las 3:00 pm.")).toEqual([]);
  });

  test("the text is the same, letter by letter, and one without figures stays as it was", () => {
    expect(html("Al-Khor viene de perder 0–2 y de empatar 1–1 con Al-Rayyan.")).toBe(
      '<p>Al-Khor viene de perder <span class="whitespace-nowrap">0–2</span> y de empatar <span class="whitespace-nowrap">1–1</span> con Al-Rayyan.</p>',
    );
    expect(whole("Juega en casa.")).toBe("Juega en casa.");
    expect(kept("El Al-Rayyan, en el puesto 7, con 21 puntos.")).toEqual([]);
  });
});
