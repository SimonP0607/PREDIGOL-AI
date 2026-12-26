/**
 * Which line of a market to see (UX-514): «0,5 · 1,5 · 2,5», the ones a parlay takes first; the quarter and the whole ones after a button.
 * In the list of a day, «La de cada partido» leaves each match at its own.
 */
import { useState } from "react";
import { t } from "../oddsText";
import { fmtLine } from "@/lib/i18n/format";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { Chip } from "./Chip";
import { sameLine } from "../data/rows";

/** 0,5 · 1,5 · 2,5: a line that never gives the stake back. */
const isHalf = (line: number) => Math.abs(line * 2) % 2 === 1;

/** The lines to offer at once and the ones after the button: with no half line among them, all at once. */
export function splitLines(lines: readonly number[]): { first: number[]; rest: number[] } {
  const first = lines.filter(isHalf);
  return first.length === 0 || first.length === lines.length
    ? { first: [...lines], rest: [] }
    : { first, rest: lines.filter((l) => !isHalf(l)) };
}

export function LineChips({
  lines,
  value,
  onChange,
  signed = false,
  ownLine = false,
  className,
}: {
  lines: readonly number[];
  /** "main" or a decimal. */
  value: string;
  onChange: (line: string) => void;
  /** A handicap's, with its sign. */
  signed?: boolean;
  /** Offer «La de cada partido». */
  ownLine?: boolean;
  className?: string | undefined;
}) {
  const { first, rest } = splitLines(lines);
  const inRest = rest.some((l) => sameLine(l, value));
  const [more, setMore] = useState(false);
  const all = more || inRest;
  const shown = all ? [...lines] : first;
  if (lines.length < 2 && !ownLine) return null;
  return (
    <ScrollStrip
      role="group"
      aria-label={t("oddspage.line.label")}
      data-testid="odds-lines"
      className="flex items-center gap-1.5 py-1"
      wrapperClassName={className}
    >
      {ownLine ? (
        <Chip on={value === "main"} onClick={() => onChange("main")} testId="odds-line-main">
          {t("oddspage.line.own")}
        </Chip>
      ) : null}
      {shown.map((l) => (
        <Chip
          key={l}
          on={value !== "main" && sameLine(l, value)}
          onClick={() => onChange(String(l))}
          testId="odds-line"
        >
          <span className="numeric">{fmtLine(l, signed)}</span>
        </Chip>
      ))}
      {rest.length > 0 && !inRest ? (
        <button
          type="button"
          aria-expanded={all}
          onClick={() => setMore((v) => !v)}
          data-testid="odds-lines-more"
          className="tap-y relative inline-flex h-9 shrink-0 items-center rounded-full px-3 text-[0.8125rem] font-medium text-primary hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t(all ? "oddspage.line.fewer" : "oddspage.line.more")}
        </button>
      ) : null}
    </ScrollStrip>
  );
}
