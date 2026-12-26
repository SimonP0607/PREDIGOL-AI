/**
 * The directory of competitions (lámina I08; UX-511): what a reader looks for in it, in the order he looks for it - the ones he follows,
 * the ones that play today and then every one, by region and country. It comes from the catalogue alone (`/competitions`). Until UX-511 it
 * was ordered and filtered by how much data each one brings, which tells a reader nothing of a competition; the console keeps that.
 */
import type { CompetitionSummary } from "@/lib/api/v1/types";
import { plain } from "@/product/matches/country";
import { placeOf } from "@/product/matches/order";
import { competitionKind, type CompetitionKind } from "./model";
import { REGIONS, regionOf, type Region } from "./region";

export interface DirectoryEntry {
  id: number;
  name: string;
  /** The country as the API names it, in English (the page writes it in the reader's language); null for an international one. */
  country: string | null;
  countryCode: string | null;
  region: Region;
  kind: CompetitionKind;
  logo: string | null;
  flag: string | null;
  /** Its matches of the product's day; 0 while it rests. */
  today: number;
  /** Where the owner's order puts it (`matches/order.ts`), the same as in Partidos. */
  place: number;
}

function international(country: string | null): boolean {
  return !country || country.trim().toLowerCase() === "world";
}

/** The competitions PrediGol follows and has a match of, in the owner's order and then by name. */
export function directoryEntries(catalogue: readonly CompetitionSummary[]): DirectoryEntry[] {
  return catalogue
    .filter((c) => c.is_tracked && c.fixtures > 0)
    .map((c) => ({
      id: c.id,
      name: c.name,
      country: international(c.country) ? null : c.country,
      countryCode: c.country_code ?? null,
      region: regionOf(c.country, c.country_code),
      kind: competitionKind(c.type),
      logo: c.logo_url ?? null,
      flag: c.flag_url ?? null,
      today: c.today ?? 0,
      place: placeOf(c),
    }))
    .sort((a, b) => a.place - b.place || a.name.localeCompare(b.name));
}

/** `countryName` is the country as the page writes it, so a search in Spanish finds «España» and «Inglaterra». */
export function searchEntries(
  entries: readonly DirectoryEntry[],
  query: string,
  countryName: (e: DirectoryEntry) => string,
): DirectoryEntry[] {
  const q = plain(query);
  if (!q) return [];
  return entries.filter((e) =>
    [e.name, countryName(e), e.country ?? ""].some((x) => plain(x).includes(q)),
  );
}

/** The reader's own, in his order, and the others that play today: the main ones first, then the ones with more matches. */
export function firstBlocks(
  entries: readonly DirectoryEntry[],
  mine: readonly number[],
): { mine: DirectoryEntry[]; today: DirectoryEntry[] } {
  const byId = new Map(entries.map((e) => [e.id, e]));
  const own = mine.map((id) => byId.get(id)).filter((e) => e !== undefined);
  const followed = new Set(own.map((e) => e.id));
  const today = entries
    .filter((e) => e.today > 0 && !followed.has(e.id))
    .sort((a, b) => a.place - b.place || b.today - a.today || a.name.localeCompare(b.name));
  return { mine: own, today };
}

export interface CountryEntries {
  /** The country as the page writes it; "" for the international competitions, which have none. */
  label: string;
  flag: string | null;
  entries: DirectoryEntry[];
}

export interface RegionGroup {
  region: Region;
  count: number;
  countries: CountryEntries[];
}

/** By region and country: the countries of the owner's order first, then by name; inside, the entries as they come. */
export function byRegion(
  entries: readonly DirectoryEntry[],
  countryName: (e: DirectoryEntry) => string,
): RegionGroup[] {
  return REGIONS.flatMap((region) => {
    const list = entries.filter((e) => e.region === region);
    if (list.length === 0) return [];
    const countries = new Map<string, DirectoryEntry[]>();
    for (const e of list) {
      const label = region === "internacional" ? "" : countryName(e);
      countries.set(label, [...(countries.get(label) ?? []), e]);
    }
    const best = (c: CountryEntries) => Math.min(...c.entries.map((e) => e.place));
    return [
      {
        region,
        count: list.length,
        countries: [...countries]
          .map(([label, found]) => ({
            label,
            flag: found.find((e) => e.flag !== null)?.flag ?? null,
            entries: found,
          }))
          .sort((a, b) => best(a) - best(b) || a.label.localeCompare(b.label)),
      },
    ];
  });
}
