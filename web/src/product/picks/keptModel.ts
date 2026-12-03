/**
 * What the owner's «Explicación guardada» reads off the kept row (IA-255): which language, which part, which conflicts. Nothing is
 * composed here: every sentence comes written by the contract in es and en.
 */
import type {
  ExplanationPartCode,
  KeptExplanation,
  KeptPart,
  KeptStatement,
} from "@/lib/api/v1/types_kept_explanation";

/** The statement in the reader's language, falling back to the other one when it came empty. */
export function statementText(s: KeptStatement, locale: "es" | "en"): string {
  return (locale === "en" ? s.en || s.es : s.es || s.en).trim();
}

/** The part with this code, or an empty one: a part the row lacks is not drawn. */
export function partOf(parts: readonly KeptPart[], code: ExplanationPartCode): KeptPart {
  return parts.find((p) => p.code === code) ?? { code, statements: [] };
}

/** The conflict codes the row carries, each once and in the order they came. */
export function conflictCodes(row: Pick<KeptExplanation, "conflicts">): string[] {
  return [...new Set(row.conflicts)];
}
