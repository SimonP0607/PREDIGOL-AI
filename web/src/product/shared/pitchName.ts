/** A player's name for a small label on a pitch: «David Larrubia» is «D. Larrubia» (lámina P07). */
import { plainName } from "@/lib/plainName";

export function pitchName(raw: string | null): string {
  // IA-350: a name stored with an entity («A. N&apos;Diaye») is read as plain text first
  const name = plainName(raw);
  if (!name) return "";
  // Lámina P07 names each player «J. Viáfara»: a full name («David Larrubia») becomes its initial and the rest - at 390 px
  // the full name was cut to «David Larr…» -; an abbreviated one, or a single name, stays as it is.
  const words = name.trim().split(/\s+/);
  if (words.length < 2 || /^\p{Lu}\.$/u.test(words[0]!)) return name.trim();
  return `${words[0]!.charAt(0).toLocaleUpperCase()}. ${words.slice(1).join(" ")}`;
}
