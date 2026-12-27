/**
 * The zone a reader looks for in their profile (UX-467, UX-473): by its city, by its country or, when neither answers, by the name
 * the zone has in their language. Apart from lib/time.ts because only that page needs it.
 */
import { holds } from "@/lib/fold";
import { getLocale, intlTag } from "@/lib/i18n";
import { regionName } from "@/product/matches/country";

const longNames = new Map<string, string>();
/** «hora estándar de Colombia»: kept as words, not as one more formatter for each of the 420 zones. */
function longName(tz: string): string {
  const key = `${intlTag()}|${tz}`;
  let name = longNames.get(key);
  if (name === undefined) {
    name =
      new Intl.DateTimeFormat(intlTag(), { timeZone: tz, timeZoneName: "long" })
        .formatToParts(new Date())
        .find((p) => p.type === "timeZoneName")?.value ?? "";
    longNames.set(key, name);
  }
  return name;
}

/** A country as the newer browsers know it: they can tell its zones (`getTimeZones`; `timeZones` in the first ones that did). */
type Region = Intl.Locale & {
  getTimeZones?: () => string[] | undefined;
  timeZones?: string[];
};

let codes: Map<string, string[]> | null = null;
/** The countries of each zone, by their code: «ES» for Europe/Madrid. Empty where the browser cannot tell. */
function countriesByZone(): Map<string, string[]> {
  if (codes) return codes;
  codes = new Map();
  for (let i = 0; i < 26 * 26; i++) {
    const code = String.fromCharCode(65 + Math.floor(i / 26), 65 + (i % 26));
    const region = new Intl.Locale(`und-${code}`) as Region;
    for (const tz of region.getTimeZones?.() ?? region.timeZones ?? [])
      codes.set(tz, [...(codes.get(tz) ?? []), code]);
  }
  return codes;
}

/** The cities whose name in Spanish is not the zone's own, which has no accents and is in English (UX-515). */
const CIUDAD: Readonly<Record<string, string>> = {
  "America/Asuncion": "Asunción",
  "America/Bogota": "Bogotá",
  "America/Cancun": "Cancún",
  "America/Cayenne": "Cayena",
  "America/Curacao": "Curazao",
  "America/Havana": "La Habana",
  "America/Los_Angeles": "Los Ángeles",
  "America/Mazatlan": "Mazatlán",
  "America/Merida": "Mérida",
  "America/Mexico_City": "Ciudad de México",
  "America/New_York": "Nueva York",
  "America/Panama": "Panamá",
  "America/Port_of_Spain": "Puerto España",
  "America/Santo_Domingo": "Santo Domingo",
  "America/Sao_Paulo": "São Paulo",
  "Atlantic/Canary": "Canarias",
  "Europe/Amsterdam": "Ámsterdam",
  "Europe/Berlin": "Berlín",
  "Europe/Brussels": "Bruselas",
  "Europe/Istanbul": "Estambul",
  "Europe/London": "Londres",
  "Europe/Moscow": "Moscú",
  "Europe/Paris": "París",
  "Europe/Rome": "Roma",
  "Europe/Stockholm": "Estocolmo",
  "Europe/Vienna": "Viena",
  "Europe/Warsaw": "Varsovia",
  "Europe/Zurich": "Zúrich",
  "Asia/Tokyo": "Tokio",
  "Asia/Seoul": "Seúl",
};

/** The city a zone is named after, as the reader writes it: «Bogotá», «Nueva York», «Buenos Aires». */
export function cityOf(tz: string): string {
  const own = getLocale() === "es" ? CIUDAD[tz] : undefined;
  return own ?? (tz.split("/").pop() ?? tz).replace(/_/g, " ");
}

/**
 * The zones that answer what was typed, with or without its accents: first by their city («Bogotá», «buenos aires»,
 * «America/Bogota»), then by their country («España», which is in no zone's name) and, when none of the two does, by the name the
 * zone has in the reader's language («Pacífico»).
 */
export function findTimeZones(zones: readonly string[], typed: string): readonly string[] {
  const words = typed.replace(/[/_]/g, " ");
  if (!words.trim()) return zones;
  const byCity = zones.filter((z) => holds(`${z.replace(/[/_]/g, " ")} ${cityOf(z)}`, words));
  const countries = countriesByZone();
  const ofCountry = (z: string) =>
    (countries.get(z) ?? []).some((code) => holds(regionName(code) ?? "", words));
  const found = [...byCity, ...zones.filter((z) => !byCity.includes(z) && ofCountry(z))];
  return found.length > 0 ? found : zones.filter((z) => holds(longName(z), words));
}
