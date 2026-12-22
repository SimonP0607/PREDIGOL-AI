/// <reference types="bun" />
/** UX-388: the tab of the browser is named after what the page shows. */
import { expect, test } from "bun:test";
import { nameTab } from "./useNamedTab";

test("it says who it is, and gives the route's title back", () => {
  const doc = { title: "Jugador · PrediGol" };
  const back = nameTab(doc, "E. Haaland");
  expect(doc.title).toBe("E. Haaland · PrediGol");
  back();
  expect(doc.title).toBe("Jugador · PrediGol");
});

test("the title another page has put since is not touched", () => {
  const doc = { title: "Jugador · PrediGol" };
  const back = nameTab(doc, "E. Haaland");
  doc.title = "Partidos · PrediGol";
  back();
  expect(doc.title).toBe("Partidos · PrediGol");
});
