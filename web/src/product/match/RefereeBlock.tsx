/**
 * «Árbitro» in Estadísticas before kick-off (plan PM, PM-08-02; BE-122; lámina I03; UX-330; UX-505): who referees, how many matches he
 * refereed in the last 400 days, and up to three figures of them - cards per match, matches with a red card, matches with a penalty -
 * beside his league's. Each figure is a line of a table; where the league falls outside what his own matches allow (the contract's
 * interval) the line says it is more or less than usual, and nothing when it is the usual. Only his public professional performance:
 * no figure crosses a referee with a team.
 *
 * Drawn only while FBI_REFEREE_BLOCK is on (`/auth/me` → `referee_block`; the route answers 404 while it is off) and only what the
 * API marks `visible`: with nothing to show (no referee named, a name not placed yet, no figure graded B or better) there is no block.
 */
import { useQuery } from "@tanstack/react-query";
import { UserRound } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import type { RefereeBlockOut } from "@/lib/api/v1/types_referees";
import { countryFromEnglish } from "@/product/matches/country";
import type { MatchCtx } from "./context";
import { figureNumber, leagueSide, refereeToShow, type ShownFigure } from "./refereeFigures";
import { t } from "./refereeBlockText";
import { Block } from "./ui";

function FigureRow({ f }: { f: ShownFigure }) {
  const side = leagueSide(f);
  const said =
    f.figure.state === "muestra_corta"
      ? t("refereeblock.shortSample")
      : side === "above" || side === "below"
        ? t(side === "above" ? "refereeblock.less" : "refereeblock.more")
        : null;
  return (
    <tr data-testid="referee-figure" data-key={f.figure.key}>
      <th scope="row" className="py-2 pr-2 text-left font-normal">
        {t(`refereeblock.fig.${f.figure.key}`)}
        {said ? (
          <span className="block text-caption text-muted-foreground" data-testid="referee-said">
            {said}
          </span>
        ) : null}
      </th>
      <td className="numeric py-2 text-right font-semibold">
        {figureNumber(f.figure.kind, f.value)}
      </td>
      <td className="numeric py-2 text-right text-muted-foreground">
        {f.league === null ? "—" : figureNumber(f.figure.kind, f.league)}
      </td>
    </tr>
  );
}

/** The block itself, from an answer the API already gave (also what the tests draw). */
export function RefereeView({
  block,
  figures,
}: {
  block: RefereeBlockOut;
  figures: ShownFigure[];
}) {
  const country = countryFromEnglish(block.referee?.country);
  return (
    <Block title={t("refereeblock.title")} icon={<UserRound aria-hidden className="h-4 w-4" />}>
      <div data-testid="referee-block" className="space-y-2">
        <div>
          <p className="flex flex-wrap items-baseline gap-x-2">
            <span className="font-display text-base font-semibold" data-testid="referee-name">
              {block.referee?.name}
            </span>
            {country ? <span className="text-caption text-muted-foreground">{country}</span> : null}
          </p>
          <p className="text-caption text-muted-foreground">
            {t("refereeblock.matches", { count: block.matches })}
          </p>
        </div>
        <table className="w-full table-fixed text-sm">
          <caption className="sr-only">{t("refereeblock.title")}</caption>
          <thead>
            <tr className="text-caption text-subtle-foreground">
              <th scope="col" className="w-1/2 pb-1 text-left font-medium">
                <span className="sr-only">{t("refereeblock.figure")}</span>
              </th>
              <th scope="col" className="pb-1 text-right font-medium">
                {t("refereeblock.his")}
              </th>
              <th scope="col" className="pb-1 text-right font-medium">
                {t("refereeblock.league")}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border/60 border-t border-border/60">
            {figures.map((f) => (
              <FigureRow key={f.figure.key} f={f} />
            ))}
          </tbody>
        </table>
        <p className="text-caption text-subtle-foreground" data-testid="referee-rule">
          {t("refereeblock.note")}
        </p>
      </div>
    </Block>
  );
}

export function RefereeBlock({ ctx }: { ctx: MatchCtx }) {
  const { refereeBlock } = usePmReaderSwitches();
  const q = useQuery({ ...live.matchReferee(ctx.fixtureId), enabled: refereeBlock });
  if (!refereeBlock) return null;
  const shown = refereeToShow(q.data);
  return shown ? <RefereeView block={shown.block} figures={shown.figures} /> : null;
}
