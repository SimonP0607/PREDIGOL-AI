/**
 * «Todo junto, en las tuyas» (UX-568), in Mi parlay: a parlay is one bet at one house, so in which of the reader's it can be put together, what
 * each would pay complete - its own prices of now, multiplied - and which selection is missing in the rest. A market prices each selection by
 * itself, so it says that it has them and gives no total. The figures above it stay the best of all the houses.
 */
import { intlTag } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import type { ParlayValidation } from "@/lib/api/v1/types_records";
import { cn } from "@/lib/utils";
import { t } from "./housesText";
import { Initial } from "./Initial";
import { wholeParlay, type Whole } from "./places";
import { useMyPlaces } from "./useMyPlaces";

/** The ones that have it whole and pay the most, first; then the ones that lack the least. Pure. */
export function inOrder(wholes: readonly Whole[]): Whole[] {
  return [...wholes].sort(
    (a, b) => a.missing.length - b.missing.length || (b.odds ?? 0) - (a.odds ?? 0),
  );
}

/** «Tiene las 3», «Le falta la 3: Córners», «Le faltan la 1 y la 4», «No tiene ninguna». */
function words({ place, missing }: Whole, legs: readonly string[]): string {
  if (missing.length === 0)
    return t(place.kind === "house" ? "mybooks.parlay.whole" : "mybooks.parlay.apart", {
      n: legs.length,
    });
  if (missing.length === legs.length) return t("mybooks.parlay.none");
  const [first = 0, ...more] = missing;
  if (more.length === 0)
    return t("mybooks.parlay.lacksOne", { n: first + 1, market: legs[first] ?? "" });
  const which = new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
    missing.map((i) => t("mybooks.parlay.nth", { n: i + 1 })),
  );
  return t("mybooks.parlay.lacks", { which });
}

export function ParlayAtMine({
  legs,
  validation,
}: {
  /** The market of each selection, in words and in the parlay's order. */
  legs: readonly string[];
  /** The server's answer for exactly these selections; null while it is on its way. */
  validation: ParlayValidation | null;
}) {
  const { mine } = useMyPlaces();
  if (!mine) return null;
  // an answer that names nobody has no price of these selections, or comes from an API older than the page
  if (validation && !validation.houses?.length && !validation.exchanges?.length) return null;
  const wholes: Whole[] = validation
    ? inOrder(wholeParlay(validation, legs.length, mine))
    : mine.all.map((place) => ({ place, odds: null, missing: [] }));
  return (
    <section
      aria-labelledby="slip-at-mine"
      aria-busy={validation === null}
      data-testid="slip-at-mine"
      className="rounded-xl border border-border bg-card p-4"
    >
      <h3 id="slip-at-mine" className="text-sm font-semibold">
        {t("mybooks.parlay.title")}
      </h3>
      <ul className="mt-1 divide-y divide-border/60">
        {wholes.map((w) => (
          <li key={w.place.key} className="flex items-center gap-3 py-2.5">
            <Initial name={w.place.name} />
            <span className="min-w-0 flex-1">
              <span className="block break-words text-sm font-semibold">{w.place.name}</span>
              <span
                className={cn(
                  "block text-caption",
                  validation && w.missing.length === 0 ? "text-primary" : "text-muted-foreground",
                )}
                data-missing={validation ? w.missing.length : undefined}
              >
                {validation ? words(w, legs) : t("mybooks.parlay.reading")}
              </span>
            </span>
            <span className="numeric text-base font-bold">
              {w.odds === null ? (
                <span aria-hidden className="text-subtle-foreground">
                  —
                </span>
              ) : (
                formatOdds(w.odds)
              )}
            </span>
          </li>
        ))}
      </ul>
      <p className="text-caption text-subtle-foreground">{t("mybooks.parlay.note")}</p>
    </section>
  );
}
