/**
 * IA-277: Intelligence's short why in the reader's language, as it comes; null when there is none (the card keeps its own
 * line). IA-296: a pick with no usable statistics behind it stays, and its why says the data do not reach to explain it -
 * never that nothing backs it.
 */
import { getLocale, t } from "@/lib/i18n";
import type { PickWhy } from "@/lib/api/v1/types_product";

export function serverWhy(why: PickWhy | null | undefined): string | null {
  if (!why) return null;
  if (why.no_statistics && (why.verdict === "sin_respaldo" || !(why.es || why.en))) {
    return t("common.whyNoStatistics");
  }
  return (getLocale() === "en" ? why.en : why.es) || why.es || null;
}
