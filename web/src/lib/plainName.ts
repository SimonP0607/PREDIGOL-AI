/**
 * A player's name in plain text when the provider stored it with HTML entities: «A. N&apos;Diaye» (IA-350, 11-dic-2026 - the
 * reading already sends it clean; the lineups, the player lists and the goals still keep the entity until the backend cleans the
 * stored names). React prints a string as it is, so «&apos;» reached the reader. Only entities are read: a name without one comes
 * back untouched, and an entity this does not know stays as it was rather than being guessed.
 */
const NAMED: Readonly<Record<string, string>> = {
  apos: "'",
  quot: '"',
  amp: "&",
  nbsp: " ",
};

export function plainName(name: string): string;
export function plainName(name: string | null): string | null;
export function plainName(name: string | null | undefined): string | null | undefined;
export function plainName(name: string | null | undefined): string | null | undefined {
  if (!name || !name.includes("&")) return name;
  return name.replace(/&(#x[0-9a-f]{1,6}|#[0-9]{1,7}|[a-z]{2,8});/gi, (entity, body: string) => {
    if (body.startsWith("#")) {
      const hex = body[1] === "x" || body[1] === "X";
      const code = Number.parseInt(body.slice(hex ? 2 : 1), hex ? 16 : 10);
      // a printable character only: never a control character, never past the last code point
      const printable =
        code >= 0x20 && code <= 0x10ffff && code !== 0x7f && (code < 0xd800 || code > 0xdfff);
      return printable ? String.fromCodePoint(code) : entity;
    }
    return NAMED[body.toLowerCase()] ?? entity;
  });
}
