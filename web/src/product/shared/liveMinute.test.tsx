import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { LiveMinute } from "./Bits";

const pill = (status: string, elapsed: number | null, extra: number | null = null) =>
  renderToStaticMarkup(<LiveMinute status={status} elapsed={elapsed} extra={extra} />);
/** The word it ends on, after its dot. */
const words = (html: string) => html.slice(0, html.lastIndexOf("</span>")).split("</span>").pop();

describe("the pill of a live match (UX-646)", () => {
  test("the minute while the ball rolls, in short codes and in the other feed's words", () => {
    expect(words(pill("2H", 67))).toBe("67&#x27;");
    expect(words(pill("First Half", 45, 2))).toBe("45+2&#x27;");
    expect(words(pill("ET", 105))).toBe("105&#x27;");
    expect(words(pill("1H", null))).toBe("En vivo");
  });

  test("a break, the penalties and a stop in their word, never the minute the clock stopped at", () => {
    expect(words(pill("HT", 45))).toBe("Descanso");
    expect(words(pill("Halftime", 45))).toBe("Descanso");
    expect(words(pill("BT", 105))).toBe("Pausa");
    expect(words(pill("P", 120))).toBe("Penaltis");
    expect(words(pill("SUSP", 55))).toBe("Suspendido");
    expect(words(pill("INT", 55))).toBe("Interrumpido");
  });

  test("a match that stopped wears amber, and its dot is still", () => {
    expect(pill("SUSP", 55)).toContain("text-warning");
    expect(pill("SUSP", 55)).not.toContain("animate-ping");
    expect(pill("2H", 55)).toContain("text-primary");
    expect(pill("2H", 55)).toContain("animate-ping");
  });
});
