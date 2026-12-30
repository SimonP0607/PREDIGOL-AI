/**
 * Which of the reader's houses and markets have a match, under its names (UX-568): «Betano», «Bet365», «Polymarket». Three at most, in the
 * reader's order, and how many more; a screen reader hears them all in one sentence.
 */
import { intlTag, t } from "@/lib/i18n";
import type { Place } from "./places";

const NAMED = 3;
const TAG =
  "inline-flex h-5 max-w-full items-center rounded-md bg-primary-soft px-1.5 text-micro font-semibold text-primary";

export function HouseTags({ places }: { places: readonly Place[] }) {
  const named = places.length > NAMED + 1 ? places.slice(0, NAMED) : places;
  const names = new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
    places.map((p) => p.name),
  );
  return (
    <span className="flex min-w-0 flex-wrap items-center gap-1" data-testid="match-houses">
      <span className="sr-only">{t("matches.row.houses", { names })}</span>
      {named.map((p) => (
        <span key={p.key} aria-hidden className={TAG}>
          <span className="truncate">{p.name}</span>
        </span>
      ))}
      {named.length < places.length ? (
        <span aria-hidden className="numeric text-micro font-semibold text-primary">
          {`+${places.length - named.length}`}
        </span>
      ) : null}
    </span>
  );
}

/** Whether two rows say the same houses, for what is drawn again only when it changes. */
export const samePlaces = (
  a: readonly Place[] | undefined,
  b: readonly Place[] | undefined,
): boolean =>
  a === b || (a?.length === b?.length && !!a && !!b && a.every((p, i) => p.key === b[i]?.key));
