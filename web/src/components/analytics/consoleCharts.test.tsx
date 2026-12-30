/// <reference types="bun" />
/** The console's charts on the frame of the reader's (UX-587): each has its name for the keyboard, and none is drawn of nothing. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { BarsChart, CalibrationChart, LineMovementChart, LinesChart, TotalChart } from "./Charts";

const say = (v: number) => String(v);

describe("the console's charts", () => {
  test("the keyboard stops on each, and hears its name", () => {
    const all = {
      Elo: (
        <LinesChart
          label="Elo"
          names={["a", "b"]}
          lines={[{ name: "x", values: [1, 2] }]}
          format={say}
        />
      ),
      Months: (
        <BarsChart label="Months" name="x" names={["a", "b"]} values={[1, -2]} format={say} />
      ),
      Calibration: (
        <CalibrationChart
          label="Calibration"
          sample="Sample"
          bins={[{ predicted: 0.2, observed: 0.3, sample: 40 }]}
        />
      ),
      Odds: (
        <LineMovementChart
          label="Odds"
          series={[{ bookmaker: "Consensus", points: [{ at: "2026-12-28T10:00:00Z", odds: 1.9 }] }]}
        />
      ),
      Units: <TotalChart label="Units" name="x" points={[{ at: "a", value: 1 }]} />,
    };
    for (const [name, chart] of Object.entries(all)) {
      const html = renderToStaticMarkup(chart);
      expect(html, name).toContain(`aria-label="${name}"`);
      expect(html, name).toContain('tabindex="0"');
      expect(html, name).toContain('role="img"');
    }
  });

  test("with nothing to draw there is no empty frame", () => {
    const nothing = [
      <LinesChart key="lines" label="x" names={[]} lines={[]} format={say} />,
      <LinesChart
        key="gaps"
        label="x"
        names={["a"]}
        lines={[{ name: "x", values: [null] }]}
        format={say}
      />,
      <BarsChart key="bars" label="x" name="x" names={[]} values={[]} format={say} />,
      <LineMovementChart key="odds" label="x" series={[]} />,
      <TotalChart key="total" label="x" name="x" points={[]} />,
    ];
    for (const chart of nothing) expect(renderToStaticMarkup(chart)).toBe("");
  });
});
