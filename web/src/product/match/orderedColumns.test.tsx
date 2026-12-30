/// <reference types="bun" />
/** Sheets P09 and P10 (UX-145): two columns at a desk, one on a phone in the sheet's order. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { OrderedColumns } from "./SummaryTab";

describe("the ordered columns", () => {
  test("each block carries its phone order; the columns read as one on a phone", () => {
    const html = renderToStaticMarkup(
      <OrderedColumns
        testId="x"
        main={[
          { key: "result", node: <p>r</p>, order: 1 },
          { key: "forecast", node: <p>f</p>, order: 3 },
        ]}
        side={[{ key: "picks", node: <p>p</p>, order: 2 }]}
      />,
    );
    expect(html).toMatch(/data-block="result" class="[^"]*order-1/);
    expect(html).toMatch(/data-block="picks" class="[^"]*order-2/);
    expect(html).toMatch(/data-block="forecast" class="[^"]*order-3/);
    expect(html.match(/class="contents /g)).toHaveLength(2);
  });

  test("with nothing for the side, one column at the desk too", () => {
    const html = renderToStaticMarkup(
      <OrderedColumns testId="x" main={[{ key: "a", node: <p>a</p>, order: 1 }]} side={[]} />,
    );
    expect(html).not.toContain("<aside");
    expect(html).not.toContain("lg:grid");
  });

  test("UX-590: asked to, the side's last block goes along with a longer page, and scrolls inside when it is taller than the window", () => {
    const columns = (along: boolean) =>
      renderToStaticMarkup(
        <OrderedColumns
          testId="x"
          along={along}
          main={[{ key: "list", node: <p>l</p>, order: 2 }]}
          side={[
            { key: "first", node: <p>f</p>, order: 1 },
            { key: "how", node: <p>h</p>, order: 3 },
          ]}
        />,
      );
    const follows = (html: string) =>
      [...html.matchAll(/data-block="(\w+)" class="[^"]*lg:sticky[^"]*lg:overflow-y-auto/g)].map(
        (m) => m[1],
      );
    expect(follows(columns(true))).toEqual(["how"]);
    // the column is as tall as the other one: a block has no room to move in one of its own height
    expect(columns(true)).toMatch(/<aside class="[^"]*lg:self-stretch/);
    expect(follows(columns(false))).toEqual([]);
    expect(columns(false)).not.toContain("self-stretch");
  });

  test("UX-488: while the block that opens a phone loads, the others are there and not painted; at a desk they are", () => {
    const columns = (holding: boolean) =>
      renderToStaticMarkup(
        <OrderedColumns
          testId="x"
          holding={holding}
          main={[{ key: "events", node: <p>e</p>, order: 3 }]}
          side={[
            { key: "stats", node: <p>s</p>, order: 2 },
            { key: "picks", node: <p>p</p>, order: 1 },
          ]}
        />,
      );
    const hidden = (html: string) =>
      [...html.matchAll(/data-block="(\w+)" class="[^"]*max-lg:invisible/g)].map((m) => m[1]);
    expect(hidden(columns(true))).toEqual(["events", "stats"]);
    expect(columns(true)).not.toMatch(/ invisible/);
    expect(hidden(columns(false))).toEqual([]);
  });
});
