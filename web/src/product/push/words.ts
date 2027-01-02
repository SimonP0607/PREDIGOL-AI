/** How the notices name this device and a moment (UX-594). */
import type { PushSystem } from "@/lib/api/v1/types_push";
import { t } from "@/lib/i18n";
import { browserSystem } from "@/lib/push";
import { formatDate, formatTime, getTimeZone, relativeDay } from "@/lib/time";

/** «hoy a las 9:02 am», «ayer a la 1:15 pm», «el sáb 16 ene a las 8:20 pm», in the reader's zone and clock. */
export function dayAndHour(at: string, now: number = Date.now()): string {
  const near = relativeDay(at, getTimeZone(), now);
  const time = formatTime(at);
  return t(/^0?1[:.]/.test(time) ? "push.when.one" : "push.when.other", {
    day: near ? t(`push.when.${near}`) : t("push.when.date", { date: formatDate(at) }),
    time,
  });
}

export function capital(text: string): string {
  return text.charAt(0).toLocaleUpperCase() + text.slice(1);
}

export function thisSystem(): PushSystem {
  return typeof navigator === "undefined"
    ? "other"
    : browserSystem(navigator.userAgent, navigator.maxTouchPoints);
}

export type Place = "phone" | "computer" | "other";

/** «Este teléfono», «Este computador»: a tablet says it is an Android or an iPad, and is called a device. */
export function placeOf(
  system: PushSystem,
  ua = typeof navigator === "undefined" ? "" : navigator.userAgent,
): Place {
  if (system === "ios") return /iPhone|iPod/.test(ua) ? "phone" : "other";
  if (system === "android") return /Mobile/.test(ua) ? "phone" : "other";
  return system === "other" ? "other" : "computer";
}

const ON: Record<Place, string> = { phone: "onPhone", computer: "onComputer", other: "onOther" };

export function placeText(place: Place): string {
  return t(`push.place.${place}`);
}

/** «En este teléfono.» */
export function onPlaceText(place: Place): string {
  return t(`push.place.${ON[place]}`);
}
