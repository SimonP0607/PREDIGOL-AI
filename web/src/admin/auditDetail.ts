/** What an event of the trail did and its detail, in the reader's language. Pure, so it is tested without a page. */
import { translateOr } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { formatDateTime, formatDateYear } from "@/lib/time";
import { deviceLabel } from "@/product/profile/device";

/** Catalog keys cannot contain dots (they are paths): "user.role_changed" -> "user_role_changed". */
export function actionLabel(action: string): string {
  return translateOr(`admin.audit.actions.${action.replace(/\./g, "_")}`, action);
}

/** The details that are money: «150.000», not «150000.00». */
const MONEY = new Set(["amount", "expected", "declared", "received"]);

/** One value of a detail, in the reader's language when the catalogue knows it: «sí», «lector», «contraseña incorrecta». */
function detailValue(v: unknown, key = ""): string {
  const text = String(v);
  if (MONEY.has(key) && /^\d+(\.\d+)?$/.test(text)) return fmtInt(Math.round(Number(text)));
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
      Array.isArray(v) ? v.map((one) => detailValue(one)).join(", ") : detailValue(v, k),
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
  "payment_id",
  "terms_version",
]);

/** "fields: language" -> "campos: idioma": the detail in a line, under what happened. */
export function detailText(detail: Record<string, unknown>): string {
  // a count of nothing is no news («parlays: 0», «otros avisos con esa referencia: 0»); that no recovery codes are left, it is
  const quiet = (k: string, v: unknown) => ONLY_INSIDE.has(k) || (v === 0 && k !== "left");
  const said = Object.fromEntries(Object.entries(detail).filter(([k, v]) => !quiet(k, v)));
  return detailRows(said)
    .map(([label, value]) => `${label}: ${value}`)
    .join(" · ");
}
