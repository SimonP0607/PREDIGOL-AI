/**
 * What the server says of the selections of «Mi parlay» (POST /me/parlays/validate: rules and arithmetic), asked once they stop changing. The
 * sheet always asks; the card at the side of a desk, only when several are of one match, which no device can add up by itself (UX-649).
 */
import { useEffect, useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { v1 } from "@/lib/api/v1/client";
import type { ParlayValidation, ValidationIssue } from "@/lib/api/v1/types_records";
import { intlTag, translateOr } from "@/lib/i18n";
import { MAX_SLIP_LEGS, MIN_SLIP_LEGS, type SlipLeg } from "./model";

/** The server is asked once the legs stop changing for this long; the client's figures show at once. */
const CHECK_DELAY_MS = 250;

export function legsBody(legs: readonly SlipLeg[]) {
  return legs.map((l) => ({
    fixture_id: l.fixture_id,
    market_key: l.market_key,
    selection: l.selection,
    line: l.line,
  }));
}

/** The value once it has stopped changing for `ms`. */
function useSettled<T>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const id = window.setTimeout(() => setSettled(value), ms);
    return () => window.clearTimeout(id);
  }, [value, ms]);
  return settled;
}

export function useSlipCheck(legs: readonly SlipLeg[], asks: boolean) {
  const settled = useSettled(legs, CHECK_DELAY_MS);
  const body = useMemo(() => legsBody(settled), [settled]);
  const check = useQuery({
    queryKey: ["v1", "me", "validate", body],
    queryFn: () => v1.validateParlay(body),
    enabled: asks && body.length > 0,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
  });
  /** The latest answer, perhaps for an earlier set of legs: only what it says of each selection is reused. */
  const latest = check.data?.data ?? null;
  // The answer for exactly these legs, or none yet.
  const current = settled === legs && !check.isPlaceholderData;
  return {
    body,
    check,
    latest,
    validation: current ? latest : null,
    failed: current && check.isError,
  };
}

/** «1, 3 y 4»: which selections, by their numbers. */
export const numbers = (legs: readonly (number | null | undefined)[]) =>
  new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
    legs.filter((n) => n !== null && n !== undefined).map(String),
  );

export function issueText(kind: "error" | "warning", issue: ValidationIssue): string {
  return translateOr(`records.slip.${kind}.${issue.code}`, issue.code, {
    leg: issue.leg,
    with: issue.with,
    min: issue.min ?? MIN_SLIP_LEGS,
    max: issue.max ?? MAX_SLIP_LEGS,
    parlays: issue.parlays,
  });
}

/**
 * The selections of one match the server does not take together: one rules the other out, holds it already, or nobody has measured how they go
 * (IA-726). Such a parlay has no odds nor chance of its own, and multiplying them is what it says not to do.
 */
export function clashes(validation: ParlayValidation | null): ValidationIssue[] {
  return validation?.errors.filter((e) => e.code.endsWith("_same_match")) ?? [];
}
