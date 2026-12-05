/** IA-277: Intelligence's short why in the reader's language, as it comes; null when there is none (the card keeps its own line). */
import { getLocale } from "@/lib/i18n";
import type { PickWhy } from "@/lib/api/v1/types_product";

export function serverWhy(why: PickWhy | null | undefined): string | null {
  if (!why) return null;
  return (getLocale() === "en" ? why.en : why.es) || why.es || null;
}
