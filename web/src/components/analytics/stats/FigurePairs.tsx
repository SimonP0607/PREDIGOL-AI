/**
 * Two teams figure by figure: what is measured and, per team, its number and its place in its league in words. On a phone the name of
 * the figure has its own line: beside the two values there was no room for it, and the list was numbers without a name (UX-351).
 */
import { isMissing } from "@/lib/api/v1/types_intelligence";
import type { StatFigure } from "@/lib/api/v1/types_stats";
import { figName, figValue } from "./format";
import { figurePlace } from "./howToRead";

export interface FigureSide {
  name: string;
  color: string;
  figures: readonly StatFigure[];
}

export function FigurePairs({
  keys,
  sides,
  short = false,
}: {
  keys: readonly string[];
  /** The section already says that each one is measured against its league (UX-505): «peor que el 60 %». */
  short?: boolean;
  sides: readonly [FigureSide, FigureSide];
}) {
  return (
    <ul className="@container divide-y divide-border">
      {keys.map((key) => {
        const pair = sides.map((side) => side.figures.find((f) => f.key === key));
        // a figure neither has is not a row of dashes: the league has no such figure (UX-557)
        if (!pair.some((figure) => figure && !isMissing(figure.value))) return null;
        return (
          <li
            key={key}
            className="grid grid-cols-2 gap-x-3 gap-y-0.5 py-1.5 text-small @[26rem]:grid-cols-[minmax(0,0.8fr)_minmax(0,1.3fr)_minmax(0,1.3fr)]"
          >
            <span className="col-span-2 text-foreground-soft @[26rem]:col-span-1">
              {figName(key)}
            </span>
            {sides.map((side, i) => {
              const figure = pair[i];
              const place = figure ? figurePlace(figure, short) : null;
              return (
                <span key={side.name} className="min-w-0">
                  <span className="sr-only">{side.name}: </span>
                  <span
                    className="numeric font-semibold @[26rem]:block"
                    style={{ color: side.color }}
                  >
                    {figure ? figValue(figure) : "—"}
                  </span>
                  {place ? <span className="text-subtle-foreground"> {place}</span> : null}
                </span>
              );
            })}
          </li>
        );
      })}
    </ul>
  );
}
