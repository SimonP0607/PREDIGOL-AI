/**
 * The explanation PrediGol Intelligence kept of a pick before its match (IA-254/IA-255): GET /admin/intelligence/explanations/{pick_id}.
 * Mirrors the row `pick_explanations_svc.detail` returns - the six-part explanation (IA-251) and the match's basic chronicle (IA-252) in
 * both languages. It is the owner's (SUPER_ADMIN) reading of what was written; a reader's route over it does not exist yet, so nothing
 * here reaches a reader. Every sentence arrives written in es and en: the client composes no phrase and no figure.
 */
import type { Iso } from "./types";

export type ExplanationVerdict = "explicable" | "en_conflicto" | "sin_respaldo";

/** The six parts, in the order the explanation reads. */
export type ExplanationPartCode =
  "seleccion" | "fundamento" | "en_contra" | "cuota" | "limites" | "auditoria";

export interface KeptStatement {
  /** What the sentence is: `hecho_a_favor`, `hecho_en_contra`, `cifra_distinta`, `sin_respaldo`, `elegido`... */
  code: string;
  es: string;
  en: string;
  /** The ids of the facts the sentence rests on (the dossier's, `S:11:win:season:all`). */
  facts: string[];
  params: Record<string, unknown>;
}

export interface KeptPart {
  code: ExplanationPartCode;
  statements: KeptStatement[];
}

export interface KeptSixParts {
  version: string;
  pick_id: number;
  fixture_id: number;
  verdict: ExplanationVerdict;
  /** Codes of what contradicts what (`cifra_distinta`, `revision_la_rebaja`, `modelos_en_desacuerdo`). */
  conflicts: string[];
  plan_hash: string;
  parts: KeptPart[];
}

export interface ChronicleCite {
  document_id: string | null;
  key: string;
  known_at: Iso | null;
  n: number | null;
  source: string;
}

export interface ChronicleLine {
  text: string;
  numbers: string[];
  cites: ChronicleCite[];
}

export interface ChronicleSection {
  key: string;
  title: string;
  empty: boolean;
  lines: ChronicleLine[];
  /** «sin dato» when the section has no line; why is in `omitted`. */
  no_data: string | null;
  omitted: string[];
}

export interface KeptChronicle {
  lang: "es" | "en";
  version: string;
  fixture_id: number;
  sections: ChronicleSection[];
}

export interface KeptExplanation {
  version: string;
  /** True when the row was written before the match began (IA-254): the only kind that counts as «lo que se sabía antes». */
  kept_before_kickoff: boolean;
  pick_id: number;
  fixture_id: number;
  home: string;
  away: string;
  kickoff_at: Iso;
  market_key: string;
  selection: string;
  line: number;
  odds: number;
  decided_at: Iso;
  built_at: Iso;
  verdict: ExplanationVerdict;
  conflicts: string[];
  /** Whether the evidence of that moment could be rebuilt. */
  rebuildable: boolean;
  explanation: KeptSixParts;
  basic: { es: KeptChronicle; en: KeptChronicle };
  /** What the job recorded about its inputs. Not shown. */
  notes?: Record<string, unknown>;
  /** The pick's result once settled (`win`, `loss`...), read after the explanation was written and shown apart from it. */
  result?: string | null;
}
