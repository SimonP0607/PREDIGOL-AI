/// <reference types="bun" />
/** The chip beside Cuotas' title (sheets C01/C06): it says only what the status the API gave says. */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { OddsStatus } from "@/lib/api/v1/types_odds_explorer";
import { chipView } from "./OddsStatusChip";

setLocale("es");
afterEach(() => setLocale("es"));

const status = (over: Partial<OddsStatus> = {}): OddsStatus => ({
  last_read_at: new Date(Date.now() - 3 * 60_000).toISOString(),
  by_horizon: [
    { horizon: "0-6h", fixtures: 8, with_price: 7, stale: 0 },
    { horizon: "6-24h", fixtures: 6, with_price: 5, stale: 0 },
  ],
  without_price: [],
  without_price_total: 2,
  schedule_minutes: [1440, 360, 90],
  tolerance_minutes: 15,
  ...over,
});

describe("chipView", () => {
  test("the matches with a price out of the matches followed, and how long ago they were read", () => {
    const v = chipView(status());
    expect(v).not.toBeNull();
    expect(v).toMatchObject({ late: false, priced: 12, fixtures: 14 });
    expect(v?.when).toBeTruthy();
  });

  test("late as soon as one price missed its capture", () => {
    const v = chipView(
      status({ by_horizon: [{ horizon: "0-6h", fixtures: 8, with_price: 7, stale: 1 }] }),
    );
    expect(v?.late).toBe(true);
  });

  test("nothing is said without an answer, a reading or a single priced match", () => {
    expect(chipView(undefined)).toBeNull();
    expect(chipView(status({ last_read_at: null }))).toBeNull();
    expect(
      chipView(status({ by_horizon: [{ horizon: "0-6h", fixtures: 3, with_price: 0, stale: 0 }] })),
    ).toBeNull();
  });
});
