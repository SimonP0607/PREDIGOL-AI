/// <reference types="bun" />
/** The letters and the colour of a team without its crest, against the list the server's picture of a match is tested with (PM-14-09). */
import { expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { crestCode } from "./crestCode";
import list from "./crestCode.cases.json";
import { TeamLogo } from "./Logos";

test("the page draws every team of the list as the server does", () => {
  expect(list.cases.length).toBeGreaterThan(10);
  for (const x of list.cases) {
    expect(crestCode(x.name)).toBe(x.code);
    const html = renderToStaticMarkup(<TeamLogo name={x.name} src={null} size={64} />);
    expect(html).toContain(`oklch(0.4 0.085 ${x.hue})`);
  }
});
