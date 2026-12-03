/**
 * The name a match's table is shown under (UX-278). The provider labels each table with its own group string, which for a
 * stage that is the whole league is often the provider's name for the league ("Premier League" for the UAE Pro League's
 * regular season), not a name the reader would give it: the data is the match's own competition and season, only the
 * label is wrong. A single "full" table is named after its stage when the label says so ("Clausura") and after the
 * competition when the label says something else; groups, rankings and aggregates keep the provider's wording.
 */
import type { StandingLine } from "@/lib/api/v1/types_center";

const norm = (s: string): string =>
  s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

/** Whether the provider's label names the stage the table ranks (one contains the other), so it tells the reader something. */
function namesTheStage(label: string, stage: string | null | undefined): boolean {
  if (!stage) return false;
  const a = norm(label);
  const b = norm(stage);
  return a !== "" && b !== "" && (a === b || a.includes(b) || b.includes(a));
}

/** The labels to print for the rows' table(s); `competition` replaces a lone provider group string that names no stage. */
export function captionLabels(rows: readonly StandingLine[], competition: string | null): string[] {
  const labels = [...new Set(rows.map((r) => r.table).filter((x): x is string => !!x))];
  const only = labels.length === 1 ? labels[0] : undefined;
  if (only === undefined || !competition) return labels;
  const first = rows.find((r) => r.table);
  // without the stage there is nothing to tell a stage's name from the provider's group string: the label stays
  if (first?.table_kind !== "full" || !first.stage) return labels;
  return namesTheStage(only, first.stage) ? labels : [competition];
}
