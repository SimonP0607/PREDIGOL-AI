import { t } from "./profileText";

/** «3 paradas · 1 encajado» (UX-358): a goalkeeper's match, or the sum of a list with his «5 porterías a cero». */
export function keeperText(
  saves: number | null,
  conceded: number | null,
  cleanSheets?: number,
): string | null {
  const parts = [
    saves !== null ? t("playerprofile.sheet.savesN", { count: saves }) : null,
    conceded !== null ? t("playerprofile.sheet.concededN", { count: conceded }) : null,
    cleanSheets ? t("playerprofile.sheet.cleanSheetsN", { count: cleanSheets }) : null,
  ].filter(Boolean);
  return parts.length > 0 ? parts.join(" · ") : null;
}
