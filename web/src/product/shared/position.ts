/** A player's position in the reader's language, for Home and for the console (UX-349: apart from the console's labels). */
import { t } from "@/lib/i18n";

const POSITION_KEY: Record<string, string> = {
  g: "goalkeeper",
  gk: "goalkeeper",
  goalkeeper: "goalkeeper",
  d: "defender",
  defender: "defender",
  m: "midfielder",
  midfielder: "midfielder",
  f: "attacker",
  attacker: "attacker",
  forward: "attacker",
};

/** A position as the provider writes it in a line-up ("G", "D", "M", "F") or a profile ("Attacker"), one way. */
export function positionLabel(position: string | null | undefined): string {
  if (!position) return "—";
  const key = POSITION_KEY[position.trim().toLowerCase()];
  return key ? t(`common.position.${key}`) : position;
}
