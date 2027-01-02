/**
 * C-19 (IA-635): the picks born from the reading of their match - the pick's own sheet and the pick at the end of the chronicle.
 *
 * Owner only today: `GET /admin/intelligence/idea-picks?hours=` (the list), `GET /admin/intelligence/matches/{id}/idea-picks` (one match, with `reading`: what was
 * said of each idea and why there is no pick) and `GET /admin/intelligence/idea-picks/{id}` (the same answer, looked up by one of its picks, of any day); 404 while
 * FBI_PICK_IDEAS is off. The public projection is the same without what is marked «private» here, and has no route yet. The examples to draw with:
 * `backend/tests/fixtures/contracts/intelligence/C-19/*.json`.
 *
 * The words come written in the two languages. One figure: `selection.figure` is the page's when the pick was given and `now.pct` the one of the last look (a quarter
 * of an hour ago at most). «N puntos más que las casas» is not said of these picks (the owner's sixth decision).
 */
import type { Iso } from "./types";

/** A field without value says why (`Missing` of the Intelligence contracts). */
export interface IdeaMissing {
  missing_reason: string;
}

/** A list that says why when it is empty. */
export interface IdeaList<T> {
  items: T[];
  missing_reason?: string;
}

export interface IdeaWords {
  es: string;
  en: string;
}

interface IdeaRef {
  id: number;
  name: string;
}

export type IdeaLayer = "formato" | "en_juego" | "llegada" | "estadistica" | "noticias";
/** Given and waiting for the official line-ups; looked at with them; changed for another (`replaced_by`); withdrawn. */
export type IdeaStands = "a_la_espera" | "confirmado" | "cambiado" | "retirado";
export type IdeaSentenceRole = "idea" | "reason" | "against" | "figure" | "depends";
export type IdeaQuestion =
  | "market"
  | "why_market"
  | "data"
  | "news"
  | "against"
  | "probability"
  | "risk"
  | "changes"
  | "when"
  | "unknown";
export type IdeaWhyNot =
  | "amistoso"
  | "sin_estadistica"
  | "sin_buscar"
  | "sin_razones"
  | "en_contra"
  /** The reasons do not speak of what the market counts: a corner asks for corners. */
  | "razones_ajenas"
  | "sin_cifra"
  | "cifra_en_contra"
  /** «Qué puede esperarse» of the match leans the other way. */
  | "contra_cronica"
  | "sin_cuota"
  | "pocas_casas"
  | "cuota_vieja"
  | "cuota_atipica"
  | "cuota_baja"
  /** «Lectura clara, sin pick»: the reading holds, and the price already has it. */
  | "precio_corto"
  | "cifra_atrasada"
  | "condiciones"
  | "en_estudio"
  /** It hangs on a player in doubt: it waits for the official line-ups. */
  | "en_duda"
  | "otra_idea";

export interface IdeaIdea {
  key:
    | "superior"
    | "abierto"
    | "cerrado"
    | "muchos_corners"
    | "pocos_corners"
    | "mas_corners"
    | "muchas_tarjetas"
    | "pocas_tarjetas"
    | "muchos_tiros"
    | "pocos_tiros";
  family: "resultado" | "goles" | "corners" | "tarjetas" | "tiros";
  /** Null when the idea is about the goals, the corners, the cards or the shots of the two. */
  side: "home" | "away" | null;
  /** A corner, a card or a shot: in evaluation even when one house alone prices it, measured apart and never in `front`. */
  apart: boolean;
  label: IdeaWords;
}

export interface IdeaSelection {
  market_key: string;
  selection: string;
  line: number;
  label: IdeaWords;
  /** The page's own figure, sealed (C-14): draw `pct`, never recompute it. */
  figure: { value: number; pct: number; as_of: Iso };
  houses: { pct: number; books: number } | IdeaMissing;
  odds: number;
  bookmaker: string;
  books: number;
  price_at: Iso;
  /** «Cuota mínima». */
  least_odds: number;
  /** Private. */
  second_odds?: number | IdeaMissing;
}

export interface IdeaReason {
  layer: IdeaLayer;
  text: IdeaWords;
  /** A fact of this very match - who is missing - and not of the ones before it. */
  confirmed: boolean;
  /** After the match: whether it was seen in it; `sin_datos` until then and when the match does not say it. */
  came_true: boolean | IdeaMissing;
}

/**
 * 1.2.0 (IA-722). How much of a unit a pick carries, as it was given: it never changes afterwards. Of the owner alone, with its why: the day he opens the units a
 * reader gets the number and nothing else.
 */
export interface IdeaStake {
  rule: string;
  /** 1, 0.5 or 0.25. 0: there was no room left for it (`bound_by`). Null: it carries none (`none`). */
  units: number | null;
  /** What it would carry with nothing else out. */
  weighed: number | null;
  /** What it is expected to be worth at the close, in per cent of what is staked: the sum of `parts`. */
  worth_pct: number | null;
  /** What adds and what takes, in per cent. The price first: it is nearly all of it. */
  parts: {
    code: "price" | "our_figure" | "own_absence" | "rival_absence";
    points: number;
    text: IdeaWords;
  }[];
  /** What keeps it at half a unit, out of prudence: nothing measured says it loses. */
  held_by: {
    code: "few_houses" | "cup" | "low_league" | "gaps" | "long_odds" | "fair_reasons";
    text: IdeaWords;
  }[];
  /** What makes it fail, with the page's own figure of it, the likeliest first: «que empaten», after «Falla si pasa esto». */
  fails: {
    code: "draw" | "loses" | "by_one" | "few_goals" | "many_goals" | "one_scoreless" | "both_score";
    pct: number;
    text: IdeaWords;
  }[];
  /** The limit that cut it: of its match (1 unit), of its competition that day (2) or of its day (10). */
  bound_by: "partido" | "competicion" | "dia" | null;
  bound_text: IdeaWords | null;
  none: "en_evaluacion" | "en_estudio" | "sin_casas" | null;
  none_text: IdeaWords | null;
}

export interface IdeaPick {
  id: number;
  match: {
    fixture_id: number;
    kickoff_at: Iso;
    /** With its country, as a card has it: «Primera División» is of several. */
    competition: IdeaRef & { country: string | null; flag_url: string | null };
    home: IdeaRef;
    away: IdeaRef;
  };
  idea: IdeaIdea;
  stands: IdeaStands;
  /** 1,30 to 2,20, or 2,20 to 3,00 (more risk). */
  band: "prioridad" | "alta";
  evidence: "alta" | "media" | "justa";
  selection: IdeaSelection;
  /** `sin_datos` once the match has started. */
  now:
    | {
        at: Iso;
        pct: number | IdeaMissing;
        odds: number | IdeaMissing;
        bookmaker: string | IdeaMissing;
        /** Whether it still pays its least odds. */
        pays: boolean;
      }
    | IdeaMissing;
  /**
   * Four to six, as it stands now; the first leads, `against` goes apart. The last one (`depends`) says what the pick still waits for and, once it has been
   * looked at again, how that look ended: «Confirmado con la alineación oficial: Mario Soto (Puerto Azul) es titular.».
   */
  text: { role: IdeaSentenceRole; es: string; en: string; refs: string[] }[];
  /** The ten, in their order: of the moment it was given and, once it was looked at with the official line-ups, without what they settled. */
  answers: { n: number; key: IdeaQuestion; lines: IdeaWords[] }[];
  reasons: IdeaReason[];
  against: IdeaList<IdeaReason>;
  risks: IdeaList<{ code: string; text: IdeaWords }>;
  news: IdeaList<{
    /** The item's own in GET /matches/{id}/news, of the moment the pick was given: it leads to its page while that item is there. */
    id: string;
    level: "confirmada" | "probable";
    side: "home" | "away" | null;
    text: IdeaWords;
    outlet: string | IdeaMissing;
    seen_at: Iso;
  }>;
  alternatives: IdeaList<{
    role: "prudente" | "arriesgada";
    label: IdeaWords;
    pct: number;
    odds: number;
  }>;
  times: { given_at: Iso; data_at: Iso; figure_at: Iso; price_at: Iso };
  /** Its whole life, from when it was given. */
  life: {
    at: Iso;
    event: "publicado" | "confirmado" | "cambiado" | "retirado";
    moved_by: "pase" | "noticia" | "alineacion" | "cuota" | "dato";
    text: IdeaWords;
    pct: number | IdeaMissing;
    odds: number | IdeaMissing;
  }[];
  replaced_by: number | IdeaMissing;
  /** The other picks of the same match: never joined in a parlay as if they were independent. */
  related: IdeaList<number>;
  /** `sin_datos` until the match ends. */
  result:
    | {
        result: "pending" | "win" | "loss" | "push" | "void" | "half_win" | "half_loss";
        profit_units: number | IdeaMissing;
        score: string | IdeaMissing;
        settled_at: Iso | IdeaMissing;
      }
    | IdeaMissing;
  /** Private: what they are put in order by; never the value. */
  strength?: number;
  /** Private. */
  layers_for?: IdeaLayer[];
  /** Private. */
  layers_against?: IdeaLayer[];
  /** Private: the price taken against the last one of the houses, in per cent. */
  closing_value_pct?: number | IdeaMissing;
  /** Private: absent in a pick given before the rule (1.2.0). */
  stake?: IdeaStake;
}

export interface IdeaPicks {
  contract: "C-19";
  contract_version: string;
  projection: "public" | "private";
  freshness: { generated_at: Iso; stale: boolean; stale_reason: string | null };
  catalogue: string;
  picks: IdeaList<IdeaPick>;
  /** The ids to show first, five at most, in order. */
  front: number[];
  /** Of one match only. */
  reading:
    | {
        read_at: Iso;
        ideas: {
          idea: IdeaIdea;
          outcome: "pick" | "sin_pick";
          why_not: IdeaWhyNot | null;
          why_text: IdeaWords | null;
          reasons: number;
          contrary: number;
        }[];
      }
    | IdeaMissing;
  /** Private: over 3,00, kept to be studied. */
  studied?: IdeaList<IdeaPick>;
}
