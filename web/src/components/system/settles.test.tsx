/// <reference types="bun" />
/**
 * Nothing changes place while a page loads (UX-488). What waits for the part over it (`settles`) and the foot of the page read, in the style
 * sheet, the marks a loading part carries: if `Loading` changed them, everything would move again and nothing would say so.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { useHold } from "@/lib/useHold";
import { LoadingBlock } from "@/product/shared/States";

const css = readFileSync(join(import.meta.dir, "../../styles.css"), "utf8");
const BUSY = '[role="status"][aria-busy="true"]';

describe("what waits for a part that is loading", () => {
  test("a loading part says so with the marks the style sheet looks for", () => {
    const html = renderToStaticMarkup(<LoadingBlock className="h-24" />);
    expect(html).toMatch(/<div[^>]*role="status"[^>]*aria-busy="true"/);
    expect(css).toContain(`@utility settles {\n  & > :is(${BUSY}, :has(${BUSY})) ~ * {`);
    expect(css).toContain(`main:has(${BUSY}) + footer {`);
  });

  test("it waits two seconds at most: a slow answer never leaves a page without the rest", () => {
    const rule = css.slice(css.indexOf("@utility settles {"), css.indexOf("main:has("));
    expect(rule).toContain("visibility: hidden;");
    expect(rule).toMatch(/animation: settled 1ms linear 2s forwards;/);
    expect(css).toMatch(/@keyframes settled \{\s*to \{\s*visibility: visible;/);
  });

  test("the foot (+18, no guarantee) comes back by itself, even on a page that never finishes loading", () => {
    const rule = css.slice(css.indexOf("main:has("), css.indexOf("@keyframes settled"));
    expect(rule).toMatch(/animation: settled 1ms linear 4s forwards;/);
  });

  test("the foot of a reader's page is the page's own next element", () => {
    const shell = readFileSync(join(import.meta.dir, "../layout/UserShell.tsx"), "utf8");
    // only a comment between them: another element there and the rule above would find nothing
    expect(shell).toMatch(/<\/main>\s*(\{\/\*[^{}]*\*\/\}\s*)?<footer/);
  });
});

function Held({ pending }: { pending: boolean }) {
  return <p>{useHold(pending) ? "waits" : "goes on"}</p>;
}

describe("the same wait where the page has to decide", () => {
  test("while something is asked for, and never when it is not", () => {
    expect(renderToStaticMarkup(<Held pending />)).toBe("<p>waits</p>");
    expect(renderToStaticMarkup(<Held pending={false} />)).toBe("<p>goes on</p>");
  });
});
