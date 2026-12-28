/**
 * A competition's phases and rounds in the reader's words, from the provider's English. The Match Center, the profiles and the
 * competition's page read the same ones (UX-351): the profiles had their own shorter list, and wrote «Championship Grupo».
 */
import type { RoundName } from "@/lib/api/v1/types";
import { getLocale, t, translateOr } from "@/lib/i18n";
import { plain, tournamentName } from "@/product/matches/country";

function slug(s: string): string {
  return s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");
}

/** A phase alone: «Clausura - Quadrangular» -> «Clausura · Cuadrangular»; what nobody has translated stays as the provider wrote it. */
export function stageLabel(s: string): string {
  const known = translateOr(`match.round.stage.${slug(s)}`, "");
  if (known) return known;
  // «Clausura - Quadrangular»: a tournament and its phase, each said in the reader's words and joined (UX-309)
  if (/\s-\s/.test(s))
    return s
      .split(/\s+-\s+/)
      .map((part) => stageLabel(part))
      .join(" · ");
  // «Round of 128» is the round with 128 teams left: «1/64 de final» in Spanish, as «Round of 16» is «Octavos de final».
  const roundOf = /^Round\s+of\s+(\d+)$/i.exec(s);
  if (roundOf?.[1]) {
    const teams = Number(roundOf[1]);
    if (teams >= 2 && teams % 2 === 0)
      return t("match.round.roundOf", { n: teams, half: teams / 2 });
  }
  const patterns: Array<[RegExp, string, string]> = [
    [/^Group\s+(.+)$/i, "match.round.group", "name"],
    // the Serie C's groups, as Italy calls them (UX-555)
    [/^Girone\s+(.+)$/i, "match.round.group", "name"],
    [/^League\s+([A-Z])$/i, "match.round.league", "name"],
    [/^(\d+)(?:st|nd|rd|th)\s+Round\s+Qualifying$/i, "match.round.qualifying", "n"],
    // the UEFA's «1st Qualifying Round» and CONMEBOL's «Qualification Round 1» (IA-510)
    [/^(\d+)(?:st|nd|rd|th)\s+Qualifying\s+Round$/i, "match.round.qualifying", "n"],
    [/^Qualification\s+Round\s+(\d+)$/i, "match.round.qualifying", "n"],
    [/^(\d+)(?:st|nd|rd|th)\s+Round\s+Qualifying\s+Replays?$/i, "match.round.replay", "n"],
    [/^(\d+)(?:st|nd|rd|th)\s+Preliminary\s+Round$/i, "match.round.preliminary", "n"],
    [/^(\d+)(?:st|nd|rd|th)\s+Round$/i, "match.round.round", "n"],
    [/^Round\s+(\d+)$/i, "match.round.round", "n"],
    [/^Period\s+(\d+)$/i, "match.round.period", "n"],
    [/^(\d+)(?:st|nd|rd|th)\s+place$/i, "match.round.place", "n"],
    [/^1\/(\d+)-finals?$/i, "match.round.fraction", "n"],
  ];
  for (const [re, key, name] of patterns) {
    const m = re.exec(s);
    if (m) return t(key, { [name]: m[1] });
  }
  return s;
}

/**
 * A table's name, from the provider's: «Primera Division: Tabla Anual» -> «Tabla Anual», «Premiership , Relegation Round» -> «Ronda por
 * la permanencia», «Groups - Group A» -> «Grupo A». The league's name in front says nothing on its own page; a women's league that
 * says so there («Serie A, Women») keeps it. One function for the Match Center, where it began (UX-301), and the competition's page,
 * which wrote the provider's words (IA-510).
 */
export function tableLabel(label: string): string {
  const parts = label.split(/\s*[:,]\s+/);
  const own = parts.length > 1 && !/^women$/i.test(parts[1] ?? "") ? parts.slice(1) : [label];
  return own
    .map((part) =>
      stageLabel(part.replace(/^Groups\s+-\s+/i, "").replace(/\s+(?:19|20)\d{2}$/, "")),
    )
    .join(" · ");
}

/** A table that says which of the year's tournaments it is: «Apertura», «Primera Division: Clausura». */
export function ofTournament(label: string): boolean {
  return /(?:^|[:,]\s*)(?:Apertura|Clausura)\b/i.test(label);
}

/**
 * Is this phase only the competition's own name, as the provider writes it or as the reader has it («World Cup», «Mundial»)? Or the group it is
 * filed by: «Girone A» of «Serie C · Grupo A», «Group 1» of «Primera Federación · Grupo 1» (UX-555).
 */
export function repeatsCompetition(phase: string, competition: string): boolean {
  return (
    plain(phase) === plain(competition) ||
    tournamentName(phase) === competition ||
    competition.endsWith(` · ${stageLabel(phase)}`)
  );
}

/**
 * "Regular Season - 31" -> "Jornada 31"; "Clausura - 11" -> "Clausura · Jornada 11". Some competitions repeat their own name as
 * the stage («Caf Confederation Cup - 2»): beside the competition's name, only the matchday (UX-352).
 */
export function roundLabel(round: string | null, competition?: string): string | null {
  if (!round) return null;
  const r = round.trim();
  const season = /^(?:Regular Season|Round)\s*-\s*(\d+)$/i.exec(r);
  if (season) return t("match.round.matchday", { n: season[1] });
  const staged = /^(.+?)\s*-\s*(\d+)$/.exec(r);
  if (staged && staged[1]) {
    if (competition && repeatsCompetition(staged[1], competition))
      return t("match.round.matchday", { n: staged[2] });
    return `${stageLabel(staged[1])} · ${t("match.round.matchday", { n: staged[2] })}`;
  }
  return stageLabel(r);
}

/**
 * What a match's round is called: the name its competition's rules give it when the provider's label is not its name (a league files
 * its promotion play-off as «Final»: «Final del playoff de ascenso»), and the label in the reader's words for every other (IA-504).
 */
export function matchRound(
  m: { round: string | null; round_name?: RoundName | null },
  competition?: string,
): string | null {
  if (m.round_name) return getLocale() === "en" ? m.round_name.en : m.round_name.es;
  return roundLabel(m.round, competition);
}

/**
 * What a match's knock-out decides, as it goes after «Decide…» (UX-397): the words its competition's rules give (IA-504: «quién juega
 * los octavos de final», «una plaza en la Premier League la próxima temporada»), or «el título» for a final that comes with its code
 * alone (IA-519). Null when the rules do not say: nothing is guessed from the name of a round.
 */
export function roundDecides(m: { round_name?: RoundName | null }): string | null {
  const name = m.round_name;
  if (!name) return null;
  const words = getLocale() === "en" ? name.decides_en : name.decides_es;
  return words || (name.decides === "title" ? t("match.tie.theTitle") : null);
}
