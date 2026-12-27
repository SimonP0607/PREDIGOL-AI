/** Profit in units of one stake: +1,30 u / −1,00 u, and in words where there is room. PrediGol handles no money. */
import { t } from "@/lib/i18n";
import { DASH, localFixed, toNumber } from "@/lib/i18n/format";

function signed(n: number): string {
  const sign = n > 0 ? "+" : n < 0 ? "−" : "";
  return `${sign}${localFixed(Math.abs(n), 2)}`;
}

export function fmtUnits(value: string | number | null | undefined): string {
  const n = toNumber(value);
  return n === null ? DASH : t("records.units", { value: signed(n) });
}

/** «+9,02 unidades». */
export function fmtUnitsLong(value: string | number | null | undefined): string {
  const n = toNumber(value);
  return n === null ? DASH : t("records.unitsLong", { value: signed(n) });
}
