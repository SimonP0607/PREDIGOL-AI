/**
 * What the chronicle says PrediGol does not have, known by its reference: of the match («De este partido PrediGol no tiene noticias
 * verificadas…», IA-533) or of a side («PrediGol no tiene resultados recientes de Monsoon…», IA-532). It says how much is known: it is no
 * reason for a selection nor against it (UX-416), and a paragraph made only of it does not tell what can go wrong (UX-417).
 */
import type { NarrativeSentence } from "@/lib/api/v1/types_reading";

const UNKNOWN = /^P:(?:missing|results\.(?:home|away))$/;

export const isUnknown = (s: Pick<NarrativeSentence, "refs">): boolean =>
  s.refs.some((r) => UNKNOWN.test(r));
