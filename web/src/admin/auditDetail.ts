/** What an event of the trail did and its detail, in the reader's language. Pure, so it is tested without a page. */
import { translateOr } from "@/lib/i18n";
import { formatDateTime, formatDateYear } from "@/lib/time";
import { deviceLabel } from "@/product/profile/device";

/** Catalog keys cannot contain dots (they are paths): "user.role_changed" -> "user_role_changed". */
export function actionLabel(action: string): string {
  return translateOr(`admin.audit.actions.${action.replace(/\./g, "_")}`, action);
}

/** One value of a detail, in the reader's language when the catalogue knows it: «sí», «lector», «contraseña incorrecta». */
function detailValue(v: unknown): string {
  const text = String(v);
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return formatDateYear(`${text}T12:00:00Z`);
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text)) return formatDateTime(text);
  return /^[A-Za-z_]+$/.test(text) ? translateOr(`admin.audit.values.${text}`, text) : text;
}

/** «Safari en iPhone»: the device a sign-in came from; null when the event does not say. */
export function deviceOf(detail: Record<string, unknown>): string | null {
  const ua = detail["user_agent"];
  return typeof ua === "string" && ua ? deviceLabel(ua) : null;
}

/** Every detail with its name, a change reading before -> after (jsonb stores keys shortest first, "to" before "from"). */
export function detailRows(detail: Record<string, unknown>): Array<readonly [string, string]> {
  const order = (k: string) => (k === "from" ? 0 : k === "to" ? 1 : 2);
  return Object.entries(detail)
    .sort(([a], [b]) => order(a) - order(b))
    .map(([k, v]) => [
      translateOr(`admin.audit.keys.${k}`, k),
      Array.isArray(v) ? v.map(detailValue).join(", ") : detailValue(v),
    ]);
}

/** What only the opened row tells: the device has a place of its own, and the rest are the machine's own references. */
const ONLY_INSIDE = new Set([
  "user_agent",
  "request_id",
  "session",
  "password_hash",
  "ip_streak",
  "grant",
  "method",
  "path",
  "status",
]);

/** "fields: language" -> "campos: idioma": the detail in a line, under what happened. */
export function detailText(detail: Record<string, unknown>): string {
  const said = Object.fromEntries(Object.entries(detail).filter(([k]) => !ONLY_INSIDE.has(k)));
  return detailRows(said)
    .map(([label, value]) => `${label}: ${value}`)
    .join(" · ");
}
