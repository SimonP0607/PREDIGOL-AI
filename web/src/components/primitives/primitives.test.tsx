/// <reference types="bun" />
/**
 * Mobile UX audit (October 2026), the Admin Console on a tablet: a key-value row cut its value ("0 · 16 hr ago"
 * read "0· 16…") and, by cutting, clipped the finger-sized reach of an explained "—" to 7 x 16 px; a table header
 * with a definition in it was too short for the definition's reach under the table's scroll box (38 px).
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { contrast, over, rootTokens } from "@/lib/a11y/contrast";
import { KeyValue } from "./Panel";
import { TableShell, TH } from "./DataTable";

describe("admin primitives on a touch screen", () => {
  test("a key-value row shows its whole value: it wraps, it is never cut", () => {
    const html = renderToStaticMarkup(<KeyValue label="Last run" value="0 · 16 hr ago" />);
    expect(html).toContain("0 · 16 hr ago");
    expect(html).not.toContain("truncate");
    expect(html).toContain("break-words");
  });

  test("a header cell with a control in it is a 44 px row on a touch screen", () => {
    const html = renderToStaticMarkup(
      <table>
        <thead>
          <tr>
            <TH>EV</TH>
          </tr>
        </thead>
      </table>,
    );
    expect(html).toContain("pointer-coarse:has-[button]:h-11");
  });

  test("what is positioned inside a table stays in its scroll box, so a phone page never widens (UX-323)", () => {
    const html = renderToStaticMarkup(
      <TableShell>
        <tbody>
          <tr>
            <td>
              A<span className="sr-only">Nivel A</span>
            </td>
          </tr>
        </tbody>
      </TableShell>,
    );
    const shell = /<div class="([^"]*)"/.exec(html)?.[1] ?? "";
    expect(shell.split(" ")).toContain("relative");
    expect(shell.split(" ")).toContain("overflow-x-auto");
  });
});

describe("the browser's own boxes (UX-481)", () => {
  test("a checkbox and a radio are painted in the system's green, not in the browser's blue", () => {
    const css = readFileSync(join(import.meta.dir, "..", "..", "styles.css"), "utf8");
    expect(css).toMatch(
      /input\[type="checkbox"\],\s*input\[type="radio"\]\s*\{\s*accent-color:\s*var\(--primary\)/,
    );
  });
});

describe("the red tag on its own tint (UX-324)", () => {
  const css = readFileSync(join(import.meta.dir, "..", "..", "styles.css"), "utf8");
  const tok = rootTokens(css);
  const token = (name: string) => {
    const c = tok[name];
    if (!c) throw new Error(`no token ${name}`);
    return c;
  };

  test("level D, «Baja» or a lost pick read at 4.5:1 or more on the background, a card and an elevated row", () => {
    for (const ground of ["background", "card", "elevated"]) {
      const base = token(ground).rgb;
      const tint = over(token("negative-soft"), base);
      const ratio = contrast(over(token("negative"), tint), tint);
      expect([ground, ratio >= 4.5]).toEqual([ground, true]);
    }
  });
});
